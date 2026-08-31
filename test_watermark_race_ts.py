import asyncio
import psycopg
from datetime import datetime, timezone
from historian.config import HistorianSettings
from historian.context_join import ContextJoinService

async def main():
    settings = HistorianSettings()
    conn1 = await psycopg.AsyncConnection.connect(settings.database_url)
    conn2 = await psycopg.AsyncConnection.connect(settings.database_url)
    
    await conn1.execute("TRUNCATE reading_context CASCADE;")
    await conn1.execute("TRUNCATE raw_readings CASCADE;")
    
    # Metadata
    await conn1.execute("INSERT INTO lines (line_id, name, plant_id) VALUES ('l1', 'Line 1', 'p1') ON CONFLICT DO NOTHING;")
    await conn1.execute("INSERT INTO machines (machine_id, name, line_id, machine_type) VALUES ('m1', 'Machine 1', 'l1', 'cnc') ON CONFLICT DO NOTHING;")
    await conn1.commit()
    
    # Precreate chunk
    await conn1.execute("INSERT INTO raw_readings (tag_id, value, source_protocol, machine_id, timestamp_utc) VALUES ('t', 1, 'mqtt', 'm1', '2023-01-01T10:00:00Z');")
    await conn1.commit()
    
    await conn1.execute("UPDATE _context_watermark SET last_processed = '1970-01-01T00:00:00Z';")
    await conn1.commit()
    
    # T0
    t0_str = '2023-01-01T10:00:00Z'
    t0_plus_150_str = '2023-01-01T10:00:00.150Z'
    
    # Transaction A starts and gets T0
    cur1 = conn1.cursor()
    await cur1.execute("""
        INSERT INTO raw_readings (tag_id, value, source_protocol, machine_id, timestamp_utc)
        VALUES ('test_tag_delayed', 10.0, 'mqtt', 'm1', %s)
        RETURNING id;
    """, (t0_str,))
    id_a = (await cur1.fetchone())[0]
    print(f"Tx A inserted row with timestamp {t0_str} (HELD OPEN)")
    
    # Simulate a transaction being held open for 150ms while Tx B runs
    await asyncio.sleep(0.15)
    
    # Transaction B gets T0 + 150ms and commits
    cur2 = conn2.cursor()
    await cur2.execute("""
        INSERT INTO raw_readings (tag_id, value, source_protocol, machine_id, timestamp_utc)
        VALUES ('test_tag_fast', 20.0, 'mqtt', 'm1', %s)
        RETURNING id;
    """, (t0_plus_150_str,))
    id_b = (await cur2.fetchone())[0]
    await conn2.commit()
    print(f"Tx B inserted row with timestamp {t0_plus_150_str} (COMMITTED)")
    
    # Watermark process runs (advances to T0 + 150ms)
    cjs = ContextJoinService(settings.database_url)
    await cjs.start()
    count1 = await cjs._resolve_context_batch()
    new_watermark = await cjs._get_watermark()
    print(f"Watermark ran. Processed {count1} rows. Max TS: {new_watermark}")
    
    # Tx A finally commits after its long 150ms delay
    await conn1.commit()
    print(f"Tx A finally COMMITTED its delayed row")
    
    # Watermark process runs again
    count2 = await cjs._resolve_context_batch()
    final_watermark = await cjs._get_watermark()
    print(f"Watermark ran again. Processed {count2} rows. Final TS: {final_watermark}")
    
    # Verify
    cur_check = conn1.cursor()
    await cur_check.execute("SELECT rb.tag_id, rb.timestamp_utc FROM raw_readings rb JOIN reading_context rc ON rb.timestamp_utc = rc.timestamp_utc AND rb.machine_id = rc.machine_id ORDER BY rb.timestamp_utc;")
    rows = await cur_check.fetchall()
    print(f"Rows safely contextualized: {[r[0] for r in rows if r[0] != 't']}")
    
    await conn1.close()
    await conn2.close()
    await cjs.stop()

if __name__ == "__main__":
    asyncio.run(main())
