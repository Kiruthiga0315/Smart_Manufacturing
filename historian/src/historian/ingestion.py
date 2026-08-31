"""Async ingestion worker — consumes telemetry from Redis Streams, bulk-inserts into TimescaleDB.

Batching strategy:
- Collects up to HISTORIAN_BATCH_SIZE (default 500) messages per batch
- Flushes every HISTORIAN_FLUSH_INTERVAL_S (default 1.0) seconds, whichever comes first
- Uses psycopg3 COPY protocol for maximum write throughput
- Acknowledges Redis messages only after successful DB write (at-least-once delivery)
"""

import asyncio
import json
import time
import signal
from datetime import datetime, timezone

import psycopg
import redis.asyncio as aioredis
import redis.exceptions

from historian.config import HistorianSettings
from historian.logging import get_logger

logger = get_logger(__name__)


class IngestionWorker:
    def __init__(self, settings: HistorianSettings) -> None:
        self._settings = settings
        self._redis: aioredis.Redis | None = None
        self._db_conn: psycopg.AsyncConnection | None = None
        self._running = False
        self._metrics = {
            "messages_ingested": 0,
            "batches_written": 0,
            "errors": 0,
        }

    async def start(self) -> None:
        self._redis = aioredis.from_url(self._settings.redis_url)
        self._db_conn = await psycopg.AsyncConnection.connect(self._settings.database_url)
        await self._ensure_consumer_group()
        self._running = True

    async def stop(self) -> None:
        self._running = False
        if self._db_conn:
            await self._db_conn.close()
        if self._redis:
            await self._redis.aclose()

    async def _ensure_consumer_group(self) -> None:
        if not self._redis:
            return
        try:
            await self._redis.xgroup_create(
                self._settings.redis_stream_key,
                self._settings.redis_consumer_group,
                id="0",
                mkstream=True
            )
        except redis.exceptions.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def _read_batch(self) -> list[tuple[str, dict]]:
        if not self._redis:
            return []
            
        block_timeout = int(self._settings.historian_flush_interval_s * 1000)
        
        try:
            response = await self._redis.xreadgroup(
                self._settings.redis_consumer_group,
                self._settings.redis_consumer_name,
                {self._settings.redis_stream_key: ">"},
                count=self._settings.historian_batch_size,
                block=block_timeout
            )
        except Exception as e:
            logger.error("redis_read_error", error=str(e))
            return []

        if not response:
            return []

        _, messages = response[0]
        
        raw_messages = []
        for msg_id, fields in messages:
            msg_id_str = msg_id.decode("utf-8") if isinstance(msg_id, bytes) else msg_id
            
            decoded_fields = {}
            for k, v in fields.items():
                dk = k.decode("utf-8") if isinstance(k, bytes) else k
                dv = v.decode("utf-8") if isinstance(v, bytes) else v
                decoded_fields[dk] = dv
                
            raw_messages.append((msg_id_str, decoded_fields))
            
        return raw_messages

    async def _parse_message(self, fields: dict) -> dict | None:
        payload_str = fields.get("payload")
        if not payload_str:
            return None
            
        try:
            payload = json.loads(payload_str)
            
            value = payload.get("value")
            try:
                value = float(value)
            except (ValueError, TypeError):
                logger.warning("non_numeric_value_skipped", payload=payload)
                return None
                
            timestamp_str = payload.get("timestamp_utc")
            if timestamp_str.endswith('Z'):
                timestamp_str = timestamp_str[:-1] + '+00:00'
            timestamp_utc = datetime.fromisoformat(timestamp_str)
            
            return {
                "tag_id": payload["tag_id"],
                "value": value,
                "unit": payload.get("unit"),
                "source_protocol": payload.get("source_protocol"),
                "machine_id": payload.get("machine_id"),
                "timestamp_utc": timestamp_utc,
                "quality": payload.get("quality"),
            }
        except Exception as e:
            logger.warning("message_parse_error", error=str(e), fields=fields)
            return None

    async def _flush_to_db(self, readings: list[dict]) -> bool:
        if not self._db_conn:
            return False
            
        try:
            async with self._db_conn.cursor() as cur:
                async with cur.copy(
                    "COPY raw_readings (tag_id, value, unit, source_protocol, machine_id, timestamp_utc, quality) FROM STDIN"
                ) as copy:
                    for r in readings:
                        await copy.write_row((
                            r["tag_id"],
                            r["value"],
                            r["unit"],
                            r["source_protocol"],
                            r["machine_id"],
                            r["timestamp_utc"],
                            r["quality"],
                        ))
            await self._db_conn.commit()
            return True
        except Exception as e:
            logger.error("db_flush_error", error=str(e))
            await self._db_conn.rollback()
            return False

    async def _acknowledge(self, message_ids: list[str]) -> None:
        if not self._redis or not message_ids:
            return
        await self._redis.xack(self._settings.redis_stream_key, self._settings.redis_consumer_group, *message_ids)

    async def run(self) -> None:
        while self._running:
            raw_messages = await self._read_batch()
            if not raw_messages:
                continue
            
            readings = []
            msg_ids = []
            for msg_id, fields in raw_messages:
                parsed = await self._parse_message(fields)
                if parsed is not None:
                    readings.append(parsed)
                    msg_ids.append(msg_id)
            
            if readings:
                t0 = time.monotonic()
                success = await self._flush_to_db(readings)
                elapsed = time.monotonic() - t0
                
                if success:
                    await self._acknowledge(msg_ids)
                    self._metrics["messages_ingested"] += len(readings)
                    self._metrics["batches_written"] += 1
                    logger.info(
                        "batch_written",
                        count=len(readings),
                        duration_ms=round(elapsed * 1000, 1),
                        total_ingested=self._metrics["messages_ingested"],
                    )
                else:
                    self._metrics["errors"] += 1
                    # Don't ack — messages will be re-delivered
                    logger.error("batch_write_failed", count=len(readings))

    @property
    def metrics(self) -> dict:
        return self._metrics.copy()


async def main() -> None:
    settings = HistorianSettings()
    
    worker = IngestionWorker(settings)
    await worker.start()
    
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(worker.stop()))
        
    try:
        await worker.run()
    finally:
        await worker.stop()

if __name__ == "__main__":
    asyncio.run(main())
