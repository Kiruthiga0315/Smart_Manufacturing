"""Add id-based watermark column and reading_context retention policy.

Revision ID: '002'
Revises: '001'
Create Date: 2026-08-31 14:30:00.000000

Fixes:
  - 1d: Watermark tracked by raw_readings.id instead of timestamp_utc,
         so late-arriving data with old timestamps is never skipped.
  - 2d: reading_context now has a 30-day retention policy matching
         raw_readings (was documented but missing from 001).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Fix 1d: Add last_id column for id-based watermark tracking.
    # Keep last_processed for backward-compat; the service now reads last_id.
    op.execute("""
    ALTER TABLE _context_watermark
        ADD COLUMN IF NOT EXISTS last_id BIGINT NOT NULL DEFAULT 0;
    """)

    # Fix 2d: Add the retention policy that was documented in
    # data-dictionary.md but missing from the 001 migration.
    op.execute(
        "SELECT add_retention_policy('reading_context', INTERVAL '30 days', if_not_exists => TRUE);"
    )


def downgrade() -> None:
    op.execute("SELECT remove_retention_policy('reading_context', if_exists => TRUE);")
    op.execute("ALTER TABLE _context_watermark DROP COLUMN IF EXISTS last_id;")
