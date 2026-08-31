"""Unit tests for the historian ingestion module.

Tests the message parsing logic and initial metrics state.
These are pure unit tests that don't require Redis or TimescaleDB.
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock

from historian.ingestion import IngestionWorker


@pytest.fixture
def worker():
    """Create an IngestionWorker with mocked settings."""
    settings = MagicMock()
    settings.redis_url = "redis://localhost:6379/0"
    settings.redis_stream_key = "smi:telemetry:stream"
    settings.redis_consumer_group = "historian"
    settings.redis_consumer_name = "historian-1"
    settings.historian_batch_size = 500
    settings.historian_flush_interval_s = 1.0
    settings.database_url = "postgresql://test:test@localhost/test"
    return IngestionWorker(settings)


@pytest.mark.asyncio
async def test_parse_message_valid(worker):
    """Verify _parse_message correctly parses a valid JSON payload."""
    payload = json.dumps({
        "tag_id": "spindle_temperature",
        "value": 42.5,
        "unit": "°C",
        "source_protocol": "opcua",
        "machine_id": "cnc-machine-01",
        "timestamp_utc": "2026-01-01T00:00:00+00:00",
        "quality": "good",
    })
    result = await worker._parse_message({"payload": payload})
    assert result is not None
    assert result["tag_id"] == "spindle_temperature"
    assert result["value"] == 42.5
    assert result["unit"] == "°C"
    assert result["source_protocol"] == "opcua"
    assert result["machine_id"] == "cnc-machine-01"
    assert result["quality"] == "good"


@pytest.mark.asyncio
async def test_parse_message_invalid_json(worker):
    """Verify _parse_message returns None for invalid JSON."""
    result = await worker._parse_message({"payload": '{"tag_id": "temp", "value":'})
    assert result is None


@pytest.mark.asyncio
async def test_parse_message_non_numeric_value(worker):
    """Verify _parse_message returns None when value is a non-numeric string."""
    payload = json.dumps({
        "tag_id": "status",
        "value": "high",
        "unit": None,
        "source_protocol": "mqtt",
        "machine_id": "m1",
        "timestamp_utc": "2026-01-01T00:00:00+00:00",
        "quality": "good",
    })
    result = await worker._parse_message({"payload": payload})
    assert result is None


@pytest.mark.asyncio
async def test_parse_message_boolean_value(worker):
    """Verify _parse_message converts boolean True→1.0, False→0.0."""
    for val, expected in [(True, 1.0), (False, 0.0)]:
        payload = json.dumps({
            "tag_id": "motor_running",
            "value": val,
            "unit": None,
            "source_protocol": "modbus",
            "machine_id": "conveyor-01",
            "timestamp_utc": "2026-01-01T00:00:00+00:00",
            "quality": "good",
        })
        result = await worker._parse_message({"payload": payload})
        assert result is not None
        assert result["value"] == expected


@pytest.mark.asyncio
async def test_parse_message_missing_payload(worker):
    """Verify _parse_message returns None when 'payload' key is missing."""
    result = await worker._parse_message({})
    assert result is None


def test_metrics_initial_state(worker):
    """Verify metrics start at zero."""
    m = worker.metrics
    assert m["messages_ingested"] == 0
    assert m["batches_written"] == 0
    assert m["errors"] == 0
