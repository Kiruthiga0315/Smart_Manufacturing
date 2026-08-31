"""Database utilities — async psycopg3 connections and bulk insert via COPY.

Provides connection helpers for both async (ingestion worker) and sync (Alembic)
usage, plus a COPY-based bulk insert function for maximum write throughput.
"""

from __future__ import annotations

import psycopg

def get_psycopg_conninfo(database_url: str) -> str:
    """Convert SQLAlchemy-style URL to psycopg conninfo string."""
    conninfo = database_url
    if conninfo.startswith("postgresql+psycopg://"):
        conninfo = conninfo.replace("postgresql+psycopg://", "postgresql://")
    return conninfo

async def get_connection(database_url: str) -> psycopg.AsyncConnection:
    """Create and return an async psycopg connection."""
    conninfo = get_psycopg_conninfo(database_url)
    return await psycopg.AsyncConnection.connect(conninfo)

def get_sync_connection(database_url: str) -> psycopg.Connection:
    """Create and return a sync psycopg connection for alembic."""
    conninfo = get_psycopg_conninfo(database_url)
    return psycopg.Connection.connect(conninfo)

async def bulk_insert_readings(conn: psycopg.AsyncConnection, readings: list[dict]) -> int:
    """Bulk insert readings into raw_readings using COPY protocol."""
    if not readings:
        return 0

    count = 0
    async with conn.cursor() as cur:
        async with cur.copy("COPY raw_readings (tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality) FROM STDIN") as copy:
            for r in readings:
                await copy.write_row((
                    r["tag_id"],
                    r["value"],
                    r.get("unit"),
                    r["source_protocol"],
                    r["machine_id"],
                    r["timestamp_utc"],
                    r.get("quality", "good"),
                ))
                count += 1
    return count

async def ensure_consumer_group(redis_client, stream_key: str, group_name: str) -> None:
    """Create the redis consumer group if it doesn't exist."""
    try:
        await redis_client.xgroup_create(
            name=stream_key,
            groupname=group_name,
            id="0",
            mkstream=True,
        )
    except Exception as exc:
        if "BUSYGROUP" not in str(exc):
            raise
