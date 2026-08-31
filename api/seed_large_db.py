import sys
import random
from datetime import datetime, timezone, timedelta
sys.path.insert(0, '/Users/kiruthiga/Smart_Manufacturing')
from analytics.db import get_engine, execute_raw
import psycopg

DATABASE_URL = "postgresql+psycopg://smi_user:smi_password_placeholder@localhost:5432/smi_db"

def seed_large():
    print("Seeding large database...")
    engine = get_engine(DATABASE_URL)
    with engine.begin() as conn:
        conn.exec_driver_sql("TRUNCATE TABLE raw_readings, anomaly_events, reading_context, batches, shifts, machines, lines, products CASCADE")
        
        # Insert line, product, batch, shift
        conn.exec_driver_sql("INSERT INTO lines (line_id, name, plant_id) VALUES ('line-001', 'Line 1', 'plant-001')")
        conn.exec_driver_sql("INSERT INTO products (sku, name, target_cycle_time_seconds) VALUES ('WIDGET-A', 'Widget A', 30.0)")
        
        start = datetime.now(timezone.utc) - timedelta(days=2)
        
        conn.exec_driver_sql(f"INSERT INTO batches (batch_id, sku, line_id, start_time, planned_quantity) VALUES ('batch-001', 'WIDGET-A', 'line-001', '{start.isoformat()}', 100000)")
        conn.exec_driver_sql(f"INSERT INTO shifts (shift_id, line_id, start_time, end_time, operator_name) VALUES ('shift-001', 'line-001', '{start.isoformat()}', '{(start + timedelta(days=3)).isoformat()}', 'Operator 1')")
        
        machines = []
        for i in range(50):
            mid = f"machine-{i:03d}"
            machines.append(mid)
            conn.exec_driver_sql(f"INSERT INTO machines (machine_id, name, line_id, machine_type) VALUES ('{mid}', 'Machine {i}', 'line-001', 'cnc')")
            conn.exec_driver_sql(f"INSERT INTO reading_context (timestamp_utc, machine_id, shift_id, batch_id) VALUES ('{start.isoformat()}', '{mid}', 'shift-001', 'batch-001')")

    # Fast insertion using psycopg3 COPY
    raw_psycopg_url = "postgresql://smi_user:smi_password_placeholder@localhost:5432/smi_db"
    with psycopg.connect(raw_psycopg_url) as conn:
        with conn.cursor() as cur:
            # 50 machines, 1 reading/sec each over 2 hours = 360,000 rows per tag? 
            # Let's do 10 readings/sec for 10 machines over 1 hour = 360,000 rows.
            # We want around ~1,000,000 rows.
            # 50 machines * 4 tags * 5000 timestamps = 1,000,000 rows
            records = []
            print("Generating 1M rows...")
            for i in range(5000):
                ts = start + timedelta(seconds=i)
                for mid in machines:
                    # tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality
                    records.append(('part_count', 1.0, 'unit', 'mqtt', mid, ts, 'good'))
                    records.append(('temperature', random.uniform(50,100), 'C', 'mqtt', mid, ts, 'good'))
                    records.append(('power', random.uniform(1000,2000), 'W', 'mqtt', mid, ts, 'good'))
                    records.append(('vibration_x', random.uniform(0, 5), 'mm/s', 'mqtt', mid, ts, 'good'))
            
            print("Executing COPY for raw_readings...")
            with cur.copy("COPY raw_readings (tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality) FROM STDIN") as copy:
                for record in records:
                    copy.write_row(record)
                    
            print("Generating 50k anomaly rows...")
            anomaly_records = []
            for i in range(1000):
                ts = start + timedelta(minutes=i)
                for mid in machines:
                    anomaly_records.append((mid, 'temperature', ts, -random.uniform(0.5, 1.0), random.uniform(100, 150)))
            
            with cur.copy("COPY anomaly_events (machine_id, tag_id, timestamp_utc, anomaly_score, raw_value) FROM STDIN") as copy:
                for record in anomaly_records:
                    copy.write_row(record)

    print("Seeding complete.")

if __name__ == '__main__':
    seed_large()
