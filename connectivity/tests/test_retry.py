"""Tests for the exponential backoff retry utility."""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock

import pytest

from connectivity.retry import compute_backoff_sequence, retry_with_backoff


class TestComputeBackoffSequence:
    """Test the deterministic backoff sequence generator."""

    def test_default_sequence(self) -> None:
        """Verify the default backoff: 1, 2, 4, 8, 16, 32, 60, 60."""
        delays = compute_backoff_sequence(8)
        assert delays == [1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 60.0, 60.0]

    def test_cap_at_max_delay(self) -> None:
        """All delays after reaching max should stay at max."""
        delays = compute_backoff_sequence(10, max_delay=10.0)
        # 1, 2, 4, 8, 10, 10, 10, 10, 10, 10
        assert all(d <= 10.0 for d in delays)
        assert delays[4:] == [10.0] * 6

    def test_custom_base_and_multiplier(self) -> None:
        """Custom base_delay and multiplier are respected."""
        delays = compute_backoff_sequence(
            4, base_delay=0.5, multiplier=3.0, max_delay=100.0
        )
        assert delays == [0.5, 1.5, 4.5, 13.5]

    def test_single_delay(self) -> None:
        """A sequence of 1 should return just the base delay."""
        delays = compute_backoff_sequence(1)
        assert delays == [1.0]

    def test_empty_sequence(self) -> None:
        """A sequence of 0 should return an empty list."""
        delays = compute_backoff_sequence(0)
        assert delays == []


class TestRetryWithBackoff:
    """Test the async retry_with_backoff function."""

    @pytest.mark.asyncio
    async def test_succeeds_first_try(self) -> None:
        """Should return immediately on first success without sleeping."""
        call_count = 0

        async def factory() -> str:
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await retry_with_backoff(factory, protocol="test")
        assert result == "ok"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retries_then_succeeds(self) -> None:
        """Should retry on failures and return once successful."""
        call_count = 0

        async def factory() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("not yet")
            return "recovered"

        result = await retry_with_backoff(
            factory,
            protocol="test",
            base_delay=0.01,  # Fast for tests
            max_delay=0.1,
        )
        assert result == "recovered"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_max_retries_exhausted(self) -> None:
        """Should raise the last exception when max_retries is exhausted."""

        async def factory() -> str:
            raise ConnectionError("always fails")

        with pytest.raises(ConnectionError, match="always fails"):
            await retry_with_backoff(
                factory,
                protocol="test",
                base_delay=0.01,
                max_retries=3,
            )

    @pytest.mark.asyncio
    async def test_on_retry_callback_called(self) -> None:
        """The on_retry callback should be called on each retry."""
        call_count = 0
        retry_log: list[tuple[int, float, str]] = []

        def on_retry(attempt: int, delay: float, exc: Exception) -> None:
            retry_log.append((attempt, delay, str(exc)))

        async def factory() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError(f"fail-{call_count}")
            return "ok"

        await retry_with_backoff(
            factory,
            protocol="test",
            base_delay=0.01,
            on_retry=on_retry,
        )

        assert len(retry_log) == 2
        assert retry_log[0][0] == 1  # First retry attempt
        assert retry_log[1][0] == 2  # Second retry attempt
        assert "fail-1" in retry_log[0][2]
        assert "fail-2" in retry_log[1][2]
