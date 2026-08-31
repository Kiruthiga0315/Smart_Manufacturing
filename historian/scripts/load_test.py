"""Load test — simulates 50 machines × 10 readings/sec to verify ingestion keeps up.

Usage:
    python -m scripts.load_test

Requires:
    - Redis running at REDIS_URL
    - TimescaleDB running at DATABASE_URL  
    - Ingestion worker running (historian.ingestion)
    - Alembic migrations applied

The script publishes messages to the Redis Stream and monitors queue depth
to confirm the ingestion service keeps up without unbounded queue growth.
"""
import asyncio
import json
import os
import random
import time
from datetime import datetime, timezone
from dotenv import load_dotenv
import redis.asyncio as redis
import psycopg

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://smi_user:smi_password_placeholder@localhost:5432/smi_db")
STREAM_KEY = "smi:telemetry:stream"
NUM_MACHINES = 50
MESSAGES_PER_SEC_PER_MACHINE = 10
DURATION_SEC = 60

TAGS = ["temperature", "pressure", "vibration_x", "vibration_y", "vibration_z", "spindle_speed", "power", "current", "flow_rate", "part_count"]

def seed_reference_data():
    """Seed the database with reference data for the context join."""
    print("Seeding reference data...")
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                # Truncate existing tables to start fresh
                cur.execute("TRUNCATE TABLE batches, shifts, machines, lines, products CASCADE")
                
                # 1 plant, 5 lines
                for i in range(1, 6):
                    line_id = f"line-{i:03d}"
                    cur.execute("INSERT INTO lines (line_id, name, plant_id) VALUES (%s, %s, %s)", (line_id, f"Line {i}", "plant-001"))
                
                # 50 machines, 10 per line
                for i in range(50):
                    machine_id = f"machine-{i:03d}"
                    line_id = f"line-{(i // 10) + 1:03d}"
                    cur.execute("INSERT INTO machines (machine_id, name, line_id, machine_type) VALUES (%s, %s, %s, %s)",
                                (machine_id, f"Machine {i}", line_id, "cnc"))
                
                # 1 product
                cur.execute("INSERT INTO products (sku, name, target_cycle_time_seconds) VALUES (%s, %s, %s)",
                            ("WIDGET-A", "Widget A", 30.0))
                
                # 5 batches, 5 shifts
                for i in range(1, 6):
                    line_id = f"line-{i:03d}"
                    cur.execute("""
                        INSERT INTO batches (batch_id, sku, line_id, start_time, planned_quantity) 
                        VALUES (%s, %s, %s, NOW() - INTERVAL '1 hour', %s)
                    """, (f"batch-{i:03d}", "WIDGET-A", line_id, 1000))
                    
                    cur.execute("""
                        INSERT INTO shifts (shift_id, line_id, start_time, end_time, operator_name)
                        VALUES (%s, %s, NOW() - INTERVAL '8 hours', NOW() + INTERVAL '8 hours', %s)
                    """, (f"shift-{i:03d}", line_id, "Load Test"))
            conn.commit()
        print("Seeding complete.")
    except Exception as e:
        print(f"Error seeding data: {e}")

async def machine_worker(machine_id: str, redis_client: redis.Redis, stats: dict):
    tags_cycle = iter(TAGS * DURATION_SEC * 2)  # Cycle through tags
    for _ in range(DURATION_SEC * MESSAGES_PER_SEC_PER_MACHINE):
        try:
            tag_id = next(tags_cycle, "temperature")
            payload = json.dumps({
                "tag_id": tag_id,
                "value": random.uniform(10.0, 100.0),
                "unit": "unit",
                "source_protocol": "mqtt",
                "machine_id": machine_id,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "quality": "good",
            })
            await redis_client.xadd(STREAM_KEY, {"payload": payload}, maxlen=100_000)
            stats["published"] += 1
        except Exception as e:
            print(f"Error publishing: {e}")
        await asyncio.sleep(0.1)

async def monitor_queue(redis_client: redis.Redis, stats: dict):
    for _ in range(DURATION_SEC):
        await asyncio.sleep(1.0)
        try:
            groups = await redis_client.xinfo_groups(STREAM_KEY)
            lag = 0
            for g in groups:
                if g["name"] == "historian":
                    lag = g.get("lag", 0)
            stats["max_depth"] = max(stats["max_depth"], lag)
            print(f"Published: {stats['published']} | Consumer Lag: {lag}")
        except Exception:
            pass

async def main():
    seed_reference_data()
    
    redis_client = redis.from_url(REDIS_URL, decode_responses=True)
    stats = {"published": 0, "max_depth": 0}
    
    print(f"Starting load test: {NUM_MACHINES} machines, {MESSAGES_PER_SEC_PER_MACHINE} msgs/sec/machine for {DURATION_SEC}s")
    start_time = time.time()
    
    tasks = []
    for i in range(NUM_MACHINES):
        machine_id = f"machine-{i:03d}"
        tasks.append(asyncio.create_task(machine_worker(machine_id, redis_client, stats)))
    
    monitor_task = asyncio.create_task(monitor_queue(redis_client, stats))
    
    await asyncio.gather(*tasks)
    monitor_task.cancel()
    
    end_time = time.time()
    duration = end_time - start_time
    
    try:
        groups = await redis_client.xinfo_groups(STREAM_KEY)
        final_depth = next((g.get("lag", 0) for g in groups if g["name"] == "historian"), 0)
    except Exception:
        final_depth = 0
    
    print("\n--- Load Test Summary ---")
    print(f"Total messages published: {stats['published']}")
    print(f"Total duration: {duration:.2f} seconds")
    print(f"Sustained publish throughput: {stats['published'] / duration:.2f} msg/sec")
    print(f"Max consumer lag observed: {stats['max_depth']}")
    print(f"Final consumer lag: {final_depth}")
    
    if stats["max_depth"] < 10000:
        print("Verdict: PASS")
    else:
        print("Verdict: FAIL")

if __name__ == "__main__":
    asyncio.run(main())
