"""Exponential backoff retry utility with structured logging.

Shared by all three protocol connectors so retry behaviour is consistent
across OPC UA, Modbus, and MQTT.
"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from connectivity.logging import get_logger

logger = get_logger("retry")

# Backoff defaults
DEFAULT_BASE_DELAY = 1.0  # seconds
DEFAULT_MAX_DELAY = 60.0  # seconds
DEFAULT_MULTIPLIER = 2.0


async def retry_with_backoff(
    coro_factory: Callable[[], Awaitable[Any]],
    *,
    protocol: str,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    multiplier: float = DEFAULT_MULTIPLIER,
    max_retries: int | None = None,
    on_retry: Callable[[int, float, Exception], None] | None = None,
) -> Any:
    """Execute an async callable with exponential backoff on failure.

    Args:
        coro_factory: Zero-arg callable returning an awaitable to attempt.
        protocol: Protocol name for log context (e.g. "opcua", "modbus").
        base_delay: Initial delay in seconds (default 1).
        max_delay: Maximum delay cap in seconds (default 60).
        multiplier: Multiplier applied on each retry (default 2).
        max_retries: Maximum number of retries (None = unlimited).
        on_retry: Optional callback invoked on every retry with (attempt, delay, error).

    Returns:
        The result of the successful coroutine call.

    Raises:
        The last exception if max_retries is exhausted.
    """
    attempt = 0
    delay = base_delay

    while True:
        try:
            return await coro_factory()
        except Exception as exc:
            attempt += 1

            if max_retries is not None and attempt > max_retries:
                logger.error(
                    "max_retries_exhausted",
                    protocol=protocol,
                    attempts=attempt,
                    error=str(exc),
                )
                raise

            logger.warning(
                "connection_degraded",
                protocol=protocol,
                attempt=attempt,
                next_retry_seconds=delay,
                error=str(exc),
                error_type=type(exc).__name__,
            )

            if on_retry is not None:
                on_retry(attempt, delay, exc)

            await asyncio.sleep(delay)
            delay = min(delay * multiplier, max_delay)


def compute_backoff_sequence(
    n: int,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    multiplier: float = DEFAULT_MULTIPLIER,
) -> list[float]:
    """Compute the first *n* backoff delays (useful for testing).

    Returns:
        List of delay values in seconds.
    """
    delays: list[float] = []
    delay = base_delay
    for _ in range(n):
        delays.append(delay)
        delay = min(delay * multiplier, max_delay)
    return delays
