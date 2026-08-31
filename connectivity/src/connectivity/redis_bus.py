"""Redis pub/sub message bus for normalized telemetry.

All protocol connectors publish TelemetryMessages here. The historian layer
(Phase 2) subscribes to this channel to persist data.
"""

from __future__ import annotations

import redis.asyncio as aioredis

from connectivity.logging import get_logger
from connectivity.models import TelemetryMessage

logger = get_logger("redis_bus")


class RedisBus:
    """Async Redis publisher for the telemetry channel."""

    def __init__(self, redis_url: str, channel: str = "smi:telemetry") -> None:
        self._redis_url = redis_url
        self._channel = channel
        self._stream_key = f"{channel}:stream"
        self._client: aioredis.Redis | None = None

    @property
    def stream_key(self) -> str:
        """Get the Redis stream key."""
        return self._stream_key

    async def connect(self) -> None:
        """Establish connection to Redis."""
        self._client = aioredis.from_url(
            self._redis_url,
            decode_responses=True,
        )
        # Verify connectivity
        await self._client.ping()
        logger.info("redis_connected", url=self._redis_url, channel=self._channel)

    async def publish(self, message: TelemetryMessage) -> None:
        """Publish a normalized telemetry message to the Redis channel and stream."""
        if self._client is None:
            logger.error("redis_not_connected", action="publish")
            return

        try:
            payload = message.to_json()
            await self._client.publish(self._channel, payload)
            
            await self._client.xadd(
                name=self._stream_key,
                fields={"payload": payload},
                maxlen=100000,
                approximate=True,
            )

            logger.debug(
                "message_published",
                channel=self._channel,
                stream_key=self._stream_key,
                tag_id=message.tag_id,
                protocol=message.source_protocol.value,
            )
        except Exception as exc:
            logger.error(
                "redis_publish_error",
                channel=self._channel,
                error=str(exc),
                error_type=type(exc).__name__,
            )

    async def close(self) -> None:
        """Close the Redis connection."""
        if self._client is not None:
            await self._client.aclose()
            logger.info("redis_disconnected")
            self._client = None
