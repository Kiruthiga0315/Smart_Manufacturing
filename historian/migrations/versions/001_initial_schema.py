"""Initial schema — relational tables, hypertables, continuous aggregate, retention policies

Revision ID: '001'
Revises: None
Create Date: 2026-08-31 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Step 1: Enable TimescaleDB extension
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")

    # Step 2: Relational tables
    op.execute("""
    CREATE TABLE IF NOT EXISTS lines (
        line_id   TEXT PRIMARY KEY,
        name      TEXT NOT NULL,
        plant_id  TEXT NOT NULL
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS machines (
        machine_id   TEXT PRIMARY KEY,
        name         TEXT NOT NULL,
        line_id      TEXT REFERENCES lines(line_id),
        machine_type TEXT NOT NULL
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS shifts (
        shift_id      TEXT PRIMARY KEY,
        line_id       TEXT REFERENCES lines(line_id),
        start_time    TIMESTAMPTZ NOT NULL,
        end_time      TIMESTAMPTZ NOT NULL,
        operator_name TEXT
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS products (
        sku                       TEXT PRIMARY KEY,
        name                      TEXT NOT NULL,
        target_cycle_time_seconds DOUBLE PRECISION
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS batches (
        batch_id         TEXT PRIMARY KEY,
        sku              TEXT REFERENCES products(sku),
        line_id          TEXT REFERENCES lines(line_id),
        start_time       TIMESTAMPTZ NOT NULL,
        end_time         TIMESTAMPTZ,
        planned_quantity INTEGER
    );
    """)

    # Step 3: Time-series hypertable
    op.execute("""
    CREATE TABLE IF NOT EXISTS raw_readings (
        id               BIGINT GENERATED ALWAYS AS IDENTITY,
        tag_id           TEXT NOT NULL,
        value            DOUBLE PRECISION NOT NULL,
        unit             TEXT,
        source_protocol  TEXT NOT NULL,
        machine_id       TEXT NOT NULL,
        timestamp_utc    TIMESTAMPTZ NOT NULL,
        quality          TEXT NOT NULL DEFAULT 'good'
    );
    """)

    op.execute("SELECT create_hypertable('raw_readings', 'timestamp_utc', if_not_exists => TRUE);")

    op.execute("""
    CREATE INDEX IF NOT EXISTS idx_readings_machine_tag_time
        ON raw_readings (machine_id, tag_id, timestamp_utc DESC);
    """)

    # Step 4: Context-join output table (also a hypertable)
    op.execute("""
    CREATE TABLE IF NOT EXISTS reading_context (
        timestamp_utc TIMESTAMPTZ NOT NULL,
        machine_id    TEXT NOT NULL,
        shift_id      TEXT REFERENCES shifts(shift_id),
        batch_id      TEXT REFERENCES batches(batch_id),
        PRIMARY KEY (machine_id, timestamp_utc)
    );
    """)

    op.execute("SELECT create_hypertable('reading_context', 'timestamp_utc', if_not_exists => TRUE);")

    op.execute("""
    CREATE INDEX IF NOT EXISTS idx_context_machine_time
        ON reading_context (machine_id, timestamp_utc DESC);
    """)

    # Step 5: Continuous aggregate — 1-minute rollups
    op.execute("""
    CREATE MATERIALIZED VIEW IF NOT EXISTS readings_1min_agg
    WITH (timescaledb.continuous) AS
    SELECT
        time_bucket('1 minute', timestamp_utc) AS bucket,
        machine_id,
        tag_id,
        AVG(value)   AS avg_value,
        MIN(value)   AS min_value,
        MAX(value)   AS max_value,
        COUNT(*)     AS sample_count
    FROM raw_readings
    GROUP BY bucket, machine_id, tag_id
    WITH NO DATA;
    """)

    # Step 6: Retention and refresh policies
    op.execute("""
    SELECT add_continuous_aggregate_policy('readings_1min_agg',
        start_offset  => INTERVAL '15 minutes',
        end_offset    => INTERVAL '1 minute',
        schedule_interval => INTERVAL '5 minutes',
        if_not_exists => TRUE);
    """)

    op.execute("SELECT add_retention_policy('raw_readings', INTERVAL '30 days', if_not_exists => TRUE);")

    op.execute("SELECT add_retention_policy('readings_1min_agg', INTERVAL '1 year', if_not_exists => TRUE);")

    # Step 7: Context join watermark tracking table
    op.execute("""
    CREATE TABLE IF NOT EXISTS _context_watermark (
        id              INTEGER PRIMARY KEY DEFAULT 1,
        last_processed  TIMESTAMPTZ NOT NULL DEFAULT '1970-01-01T00:00:00Z',
        updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT single_row CHECK (id = 1)
    );
    """)

    op.execute("""
    INSERT INTO _context_watermark (id, last_processed)
    VALUES (1, '1970-01-01T00:00:00Z')
    ON CONFLICT (id) DO NOTHING;
    """)


def downgrade() -> None:
    # 1. Drop retention policies
    op.execute("SELECT remove_retention_policy('readings_1min_agg', if_exists => TRUE);")
    op.execute("SELECT remove_retention_policy('raw_readings', if_exists => TRUE);")
    
    # 2. Drop continuous aggregate policy
    op.execute("SELECT remove_continuous_aggregate_policy('readings_1min_agg', if_exists => TRUE);")
    
    # 3. DROP MATERIALIZED VIEW readings_1min_agg
    op.execute("DROP MATERIALIZED VIEW IF EXISTS readings_1min_agg;")
    
    # 4. DROP TABLE reading_context
    op.execute("DROP TABLE IF EXISTS reading_context;")
    
    # 5. DROP TABLE raw_readings
    op.execute("DROP TABLE IF EXISTS raw_readings;")
    
    # 6. DROP TABLE batches
    op.execute("DROP TABLE IF EXISTS batches;")
    
    # 7. DROP TABLE products  
    op.execute("DROP TABLE IF EXISTS products;")
    
    # 8. DROP TABLE shifts
    op.execute("DROP TABLE IF EXISTS shifts;")
    
    # 9. DROP TABLE machines
    op.execute("DROP TABLE IF EXISTS machines;")
    
    # 10. DROP TABLE lines
    op.execute("DROP TABLE IF EXISTS lines;")
    
    # 11. DROP TABLE _context_watermark
    op.execute("DROP TABLE IF EXISTS _context_watermark;")
