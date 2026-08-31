import asyncio
import psycopg
from historian.config import HistorianSettings
from historian.context_join import ContextJoinService

async def main():
    settings = HistorianSettings()
    conn1 = await psycopg.AsyncConnection.connect(settings.database_url)
    conn2 = await psycopg.AsyncConnection.connect(settings.database_url)
    
    await conn1.execute("TRUNCATE reading_context CASCADE;")
    await conn1.execute("TRUNCATE raw_readings CASCADE;")
    await conn1.execute("UPDATE _context_watermark SET last_id = 0;")
    
    # Insert required metadata
    await conn1.execute("INSERT INTO lines (line_id, name, plant_id) VALUES ('l1', 'Line 1', 'p1') ON CONFLICT DO NOTHING;")
    await conn1.execute("INSERT INTO machines (machine_id, name, line_id, machine_type) VALUES ('m1', 'Machine 1', 'l1', 'cnc') ON CONFLICT DO NOTHING;")
    await conn1.commit()
    
    # Pre-create chunk to avoid locks
    await conn1.execute("INSERT INTO raw_readings (tag_id, value, source_protocol, machine_id, timestamp_utc) VALUES ('t', 1, 'mqtt', 'm1', '2023-01-01T10:00:00Z');")
    await conn1.commit()
    
    # Reset watermark to last_id of the dummy row so it's ignored
    cur1 = conn1.cursor()
    await cur1.execute("SELECT MAX(id) FROM raw_readings;")
    dummy_id = (await cur1.fetchone())[0]
    await cur1.execute("UPDATE _context_watermark SET last_id = %s;", (dummy_id,))
    await conn1.commit()
    
    # Transaction A starts and inserts
    await cur1.execute("""
        INSERT INTO raw_readings (tag_id, value, source_protocol, machine_id, timestamp_utc)
        VALUES ('test_tag_A', 10.0, 'mqtt', 'm1', '2023-01-01T10:05:00Z')
        RETURNING id;
    """)
    id_a = (await cur1.fetchone())[0]
    print(f"Tx A inserted row with ID: {id_a} (Not yet committed)")
    
    # Transaction B starts, inserts, and COMMITS
    cur2 = conn2.cursor()
    await cur2.execute("""
        INSERT INTO raw_readings (tag_id, value, source_protocol, machine_id, timestamp_utc)
        VALUES ('test_tag_B', 20.0, 'mqtt', 'm1', '2023-01-01T10:06:00Z')
        RETURNING id;
    """)
    id_b = (await cur2.fetchone())[0]
    await conn2.commit()
    print(f"Tx B inserted row with ID: {id_b} (COMMITTED)")
    
    # Run Watermark process
    cjs = ContextJoinService(settings.database_url)
    await cjs.start()
    count1 = await cjs._resolve_context_batch()
    new_watermark = await cjs._get_watermark()
    print(f"Watermark process ran. Processed {count1} rows. New watermark_id: {new_watermark}")
    
    # Now Tx A COMMITS
    await conn1.commit()
    print(f"Tx A COMMITTED its row (ID: {id_a})")
    
    # Run Watermark process again
    count2 = await cjs._resolve_context_batch()
    final_watermark = await cjs._get_watermark()
    print(f"Watermark process ran again. Processed {count2} rows. Final watermark_id: {final_watermark}")
    
    # Check what made it into reading_context
    cur_check = conn1.cursor()
    await cur_check.execute("SELECT rb.tag_id, rb.id FROM raw_readings rb JOIN reading_context rc ON rb.timestamp_utc = rc.timestamp_utc AND rb.machine_id = rc.machine_id ORDER BY rb.id;")
    rows = await cur_check.fetchall()
    print(f"Rows in reading_context: {rows}")
    
    await conn1.close()
    await conn2.close()
    await cjs.stop()

if __name__ == "__main__":
    asyncio.run(main())
