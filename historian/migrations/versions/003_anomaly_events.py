"""anomaly events

Revision ID: 003
Revises: 002
Create Date: 2026-08-31 19:27:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE IF NOT EXISTS anomaly_events (
        id              BIGINT GENERATED ALWAYS AS IDENTITY,
        machine_id      TEXT NOT NULL,
        tag_id          TEXT NOT NULL,
        timestamp_utc   TIMESTAMPTZ NOT NULL,
        anomaly_score   DOUBLE PRECISION NOT NULL,
        raw_value       DOUBLE PRECISION NOT NULL
    );
    """)
    op.execute("SELECT create_hypertable('anomaly_events', 'timestamp_utc', if_not_exists => TRUE);")
    op.execute("CREATE INDEX idx_anomaly_machine_time ON anomaly_events (machine_id, timestamp_utc DESC);")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS anomaly_events;")
