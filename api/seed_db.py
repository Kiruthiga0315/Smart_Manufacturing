import sys
import random
from datetime import datetime, timezone, timedelta
sys.path.insert(0, '/Users/kiruthiga/Smart_Manufacturing')
from analytics.db import get_engine, execute_raw
import psycopg

DATABASE_URL = "postgresql+psycopg://smi_user:smi_password_placeholder@localhost:5432/smi_db"

def seed():
    print("Seeding database...")
    engine = get_engine(DATABASE_URL)
    with engine.begin() as conn:
        conn.exec_driver_sql("TRUNCATE TABLE raw_readings, anomaly_events, reading_context, batches, shifts, machines, lines, products CASCADE")
        
        # Insert line, machine, product, batch
        conn.exec_driver_sql("INSERT INTO lines (line_id, name, plant_id) VALUES ('line-001', 'Line 1', 'plant-001')")
        conn.exec_driver_sql("INSERT INTO machines (machine_id, name, line_id, machine_type) VALUES ('machine-001', 'Machine 1', 'line-001', 'cnc')")
        conn.exec_driver_sql("INSERT INTO products (sku, name, target_cycle_time_seconds) VALUES ('WIDGET-A', 'Widget A', 30.0)")
        
        start = datetime.now(timezone.utc) - timedelta(days=1)
        
        conn.exec_driver_sql(f"INSERT INTO batches (batch_id, sku, line_id, start_time, planned_quantity) VALUES ('batch-001', 'WIDGET-A', 'line-001', '{start.isoformat()}', 1000)")
        conn.exec_driver_sql(f"INSERT INTO shifts (shift_id, line_id, start_time, end_time, operator_name) VALUES ('shift-001', 'line-001', '{start.isoformat()}', '{(start + timedelta(hours=8)).isoformat()}', 'Operator 1')")
        
        print("Inserting raw readings...")
        for i in range(1000):
            ts = start + timedelta(minutes=i)
            # Context
            conn.exec_driver_sql(f"INSERT INTO reading_context (timestamp_utc, machine_id, shift_id, batch_id) VALUES ('{ts.isoformat()}', 'machine-001', 'shift-001', 'batch-001')")
            
            # part count (1 per minute)
            conn.exec_driver_sql(f"INSERT INTO raw_readings (tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality) VALUES ('part_count', 1, 'unit', 'mqtt', 'machine-001', '{ts.isoformat()}', 'good')")
            # temp
            conn.exec_driver_sql(f"INSERT INTO raw_readings (tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality) VALUES ('temperature', {random.uniform(50, 100)}, 'C', 'mqtt', 'machine-001', '{ts.isoformat()}', 'good')")
            # power
            conn.exec_driver_sql(f"INSERT INTO raw_readings (tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality) VALUES ('power', {random.uniform(1000, 2000)}, 'W', 'mqtt', 'machine-001', '{ts.isoformat()}', 'good')")

        print("Inserting anomaly events...")
        for i in range(10):
            ts = start + timedelta(hours=i)
            conn.exec_driver_sql(f"INSERT INTO anomaly_events (machine_id, tag_id, timestamp_utc, anomaly_score, raw_value) VALUES ('machine-001', 'temperature', '{ts.isoformat()}', -0.8, 120.5)")

    print("Seeding complete.")

if __name__ == '__main__':
    seed()
