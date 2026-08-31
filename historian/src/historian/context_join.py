"""Context-join service — resolves shift and batch context for raw readings.

Runs as a separate async task alongside ingestion. Processes newly-inserted
raw readings in micro-batches, looking up which shift and batch were active
on each machine's production line at the reading's timestamp.

## Design Decision: Separate reading_context table

We use a separate `reading_context` hypertable rather than denormalizing
shift_id/batch_id onto raw_readings for these reasons:

1. THROUGHPUT: raw_readings uses COPY-based bulk insert for max throughput.
   Adding context resolution to the hot path would add a DB round-trip
   per batch and slow ingestion by ~3-5x.

2. CORRECTNESS: Shifts and batches are created/modified by operators in
   real time. Denormalized FKs would need retroactive updates when a shift
   is extended or a batch is reassigned.

3. QUERY EFFICIENCY: For OEE time-range queries, the analytics layer joins
   raw_readings with reading_context on (machine_id, timestamp_utc) range.
   TimescaleDB's chunk-pruning handles this efficiently since both tables
   are hypertables partitioned on timestamp_utc.

4. DECOUPLING: Context resolution runs independently, so ingestion throughput
   is never blocked by context lookups or metadata table queries.
"""

import asyncio
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row

from historian.logging import get_logger

logger = get_logger(__name__)


class ContextJoinService:
    def __init__(self, database_url: str, interval_s: float = 5.0) -> None:
        self._database_url = database_url
        self._interval_s = interval_s
        self._running = False
        self._db_conn: psycopg.AsyncConnection | None = None

    async def start(self) -> None:
        self._db_conn = await psycopg.AsyncConnection.connect(
            self._database_url, row_factory=dict_row
        )
        self._running = True

    async def stop(self) -> None:
        self._running = False
        if self._db_conn:
            await self._db_conn.close()

    async def _get_watermark(self) -> datetime:
        """Return the last processed raw_readings timestamp."""
        if not self._db_conn:
            return datetime(1970, 1, 1, tzinfo=timezone.utc)

        async with self._db_conn.cursor() as cur:
            await cur.execute("SELECT last_processed FROM _context_watermark LIMIT 1")
            row = await cur.fetchone()
            if row and row["last_processed"]:
                return row["last_processed"]
            return datetime(1970, 1, 1, tzinfo=timezone.utc)

    async def _update_watermark(self, ts: datetime) -> None:
        """Advance the watermark to the given raw_readings.timestamp_utc."""
        if not self._db_conn:
            return

        async with self._db_conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO _context_watermark (id, last_processed)
                VALUES (1, %(ts)s)
                ON CONFLICT (id) DO UPDATE SET last_processed = EXCLUDED.last_processed
                """,
                {"ts": ts},
            )
            await self._db_conn.commit()

    async def _resolve_context_batch(self) -> int:
        if not self._db_conn:
            return 0

        watermark_ts = await self._get_watermark()

        query = """
        WITH readings_batch AS (
            SELECT r.id, r.timestamp_utc, r.machine_id, m.line_id
            FROM raw_readings r
            JOIN machines m ON m.machine_id = r.machine_id
            WHERE r.timestamp_utc > (%(watermark_ts)s - INTERVAL '300 milliseconds')
            ORDER BY r.timestamp_utc
            LIMIT 5000
        ),
        contextualized AS (
            SELECT DISTINCT
                rb.timestamp_utc,
                rb.machine_id,
                s.shift_id,
                b.batch_id
            FROM readings_batch rb
            LEFT JOIN shifts s ON s.line_id = rb.line_id
                AND s.start_time <= rb.timestamp_utc
                AND s.end_time > rb.timestamp_utc
            LEFT JOIN batches b ON b.line_id = rb.line_id
                AND b.start_time <= rb.timestamp_utc
                AND (b.end_time IS NULL OR b.end_time > rb.timestamp_utc)
        ),
        inserted AS (
            INSERT INTO reading_context (timestamp_utc, machine_id, shift_id, batch_id)
            SELECT timestamp_utc, machine_id, shift_id, batch_id FROM contextualized
            ON CONFLICT (machine_id, timestamp_utc) DO NOTHING
            RETURNING timestamp_utc
        )
        SELECT COUNT(*) as count, MAX(timestamp_utc) as max_ts FROM readings_batch;
        """

        async with self._db_conn.cursor() as cur:
            await cur.execute(query, {"watermark_ts": watermark_ts})
            result = await cur.fetchone()
            await self._db_conn.commit()

            if not result or not result["count"]:
                return 0

            count = result["count"]
            max_ts = result["max_ts"]

            if max_ts:
                # --- Fix 1b: detect overlapping shifts in this batch ---
                await self._check_overlaps(watermark_ts, max_ts)
                await self._update_watermark(max_ts)

            return count

    async def _check_overlaps(self, from_ts: datetime, to_ts: datetime) -> None:
        """Log a warning if any readings in [from_ts - 1min, to_ts] matched multiple shifts."""
        if not self._db_conn:
            return
        overlap_query = """
        SELECT r.machine_id, r.timestamp_utc, COUNT(DISTINCT s.shift_id) as shift_count
        FROM raw_readings r
        JOIN machines m ON m.machine_id = r.machine_id
        JOIN shifts s ON s.line_id = m.line_id
            AND s.start_time <= r.timestamp_utc
            AND s.end_time > r.timestamp_utc
        WHERE r.timestamp_utc > (%(from_ts)s - INTERVAL '300 milliseconds') AND r.timestamp_utc <= %(to_ts)s
        GROUP BY r.machine_id, r.timestamp_utc
        HAVING COUNT(DISTINCT s.shift_id) > 1
        LIMIT 5;
        """
        async with self._db_conn.cursor() as cur:
            await cur.execute(overlap_query, {"from_ts": from_ts, "to_ts": to_ts})
            rows = await cur.fetchall()
            for row in rows:
                logger.warning(
                    "overlapping_shifts_detected",
                    machine_id=row["machine_id"],
                    timestamp_utc=str(row["timestamp_utc"]),
                    shift_count=row["shift_count"],
                )

    async def run(self) -> None:
        while self._running:
            try:
                count = await self._resolve_context_batch()
                if count > 0:
                    logger.info("context_batch_resolved", count=count)
                else:
                    await asyncio.sleep(self._interval_s)
            except Exception as exc:
                logger.error("context_join_error", error=str(exc))
                await asyncio.sleep(self._interval_s)
