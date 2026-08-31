"""Tests for the MQTT subscriber connector."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from connectivity.mqtt_client import MQTTConnector, _parse_mqtt_payload
from connectivity.models import QualityFlag, SourceProtocol


class TestParseMQTTPayload:
    """Test MQTT JSON payload parsing into TelemetryMessage."""

    def test_valid_full_payload(self) -> None:
        """Should parse a complete JSON payload."""
        payload = json.dumps({
            "tag_id": "temperature_01",
            "value": 72.5,
            "unit": "°C",
            "machine_id": "press-01",
            "quality": "good",
            "timestamp_utc": "2025-01-01T00:00:00+00:00",
        }).encode()

        msg = _parse_mqtt_payload(payload, "factory/line1/sensor/temp")
        assert msg is not None
        assert msg.tag_id == "temperature_01"
        assert msg.value == 72.5
        assert msg.unit == "°C"
        assert msg.machine_id == "press-01"
        assert msg.source_protocol == SourceProtocol.MQTT
        assert msg.quality == QualityFlag.GOOD

    def test_minimal_payload(self) -> None:
        """Should handle a payload with only the required 'value' field."""
        payload = json.dumps({"value": 42}).encode()
        msg = _parse_mqtt_payload(payload, "factory/line1/sensor/count")
        assert msg is not None
        assert msg.value == 42
        # tag_id should fall back to topic
        assert msg.tag_id == "factory/line1/sensor/count"
        assert msg.machine_id == "mqtt-unknown"
        assert msg.unit is None

    def test_missing_value_returns_none(self) -> None:
        """Should return None when 'value' is missing."""
        payload = json.dumps({"tag_id": "test"}).encode()
        msg = _parse_mqtt_payload(payload, "test/topic")
        assert msg is None

    def test_invalid_json_returns_none(self) -> None:
        """Should return None on invalid JSON."""
        msg = _parse_mqtt_payload(b"not json at all", "test/topic")
        assert msg is None

    def test_invalid_utf8_returns_none(self) -> None:
        """Should return None on non-UTF8 bytes."""
        msg = _parse_mqtt_payload(b"\xff\xfe", "test/topic")
        assert msg is None

    def test_unknown_quality_becomes_uncertain(self) -> None:
        """Unknown quality string should map to UNCERTAIN."""
        payload = json.dumps({
            "value": 1,
            "quality": "completely_unknown_value",
        }).encode()
        msg = _parse_mqtt_payload(payload, "test/topic")
        assert msg is not None
        assert msg.quality == QualityFlag.UNCERTAIN

    def test_bad_quality(self) -> None:
        """Should correctly parse 'bad' quality flag."""
        payload = json.dumps({
            "value": 0,
            "quality": "bad",
        }).encode()
        msg = _parse_mqtt_payload(payload, "test/topic")
        assert msg is not None
        assert msg.quality == QualityFlag.BAD

    def test_bool_value(self) -> None:
        """Should handle boolean values."""
        payload = json.dumps({"value": True, "tag_id": "switch_01"}).encode()
        msg = _parse_mqtt_payload(payload, "test/topic")
        assert msg is not None
        assert msg.value is True

    def test_string_value(self) -> None:
        """Should handle string values."""
        payload = json.dumps({
            "value": "RUNNING",
            "tag_id": "machine_state",
        }).encode()
        msg = _parse_mqtt_payload(payload, "test/topic")
        assert msg is not None
        assert msg.value == "RUNNING"
