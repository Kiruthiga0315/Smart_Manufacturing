"""Tests for the TelemetryMessage normalization model."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from connectivity.models import QualityFlag, SourceProtocol, TelemetryMessage


class TestTelemetryMessageCreation:
    """Test creating TelemetryMessages from raw data."""

    def test_from_raw_with_all_fields(self) -> None:
        """Should create a valid message when all fields are provided."""
        msg = TelemetryMessage.from_raw(
            tag_id="temperature_01",
            value=72.5,
            unit="°C",
            source_protocol=SourceProtocol.OPCUA,
            machine_id="cnc-01",
            quality=QualityFlag.GOOD,
            timestamp_utc="2025-01-01T00:00:00+00:00",
        )
        assert msg.tag_id == "temperature_01"
        assert msg.value == 72.5
        assert msg.unit == "°C"
        assert msg.source_protocol == SourceProtocol.OPCUA
        assert msg.machine_id == "cnc-01"
        assert msg.quality == QualityFlag.GOOD
        assert msg.timestamp_utc == "2025-01-01T00:00:00+00:00"

    def test_from_raw_defaults(self) -> None:
        """Should use sensible defaults when optional fields are omitted."""
        msg = TelemetryMessage.from_raw(
            tag_id="pressure_01",
            value=120,
            source_protocol=SourceProtocol.MODBUS,
            machine_id="press-01",
        )
        assert msg.unit is None
        assert msg.quality == QualityFlag.GOOD
        # timestamp_utc should be auto-generated
        assert msg.timestamp_utc is not None
        # Should be a valid ISO 8601 string
        parsed = datetime.fromisoformat(msg.timestamp_utc)
        assert parsed.tzinfo is not None

    def test_from_raw_bad_quality(self) -> None:
        """Should accept 'bad' quality flag."""
        msg = TelemetryMessage.from_raw(
            tag_id="vibration_01",
            value=0,
            source_protocol=SourceProtocol.MQTT,
            machine_id="motor-01",
            quality=QualityFlag.BAD,
        )
        assert msg.quality == QualityFlag.BAD


class TestTelemetryMessageValueTypes:
    """Test that TelemetryMessage accepts all value types."""

    def test_float_value(self) -> None:
        msg = TelemetryMessage.from_raw(
            tag_id="t1", value=3.14, source_protocol=SourceProtocol.OPCUA, machine_id="m1"
        )
        assert msg.value == 3.14

    def test_int_value(self) -> None:
        msg = TelemetryMessage.from_raw(
            tag_id="t2", value=42, source_protocol=SourceProtocol.MODBUS, machine_id="m2"
        )
        assert msg.value == 42

    def test_bool_value(self) -> None:
        msg = TelemetryMessage.from_raw(
            tag_id="t3", value=True, source_protocol=SourceProtocol.OPCUA, machine_id="m3"
        )
        assert msg.value is True

    def test_string_value(self) -> None:
        msg = TelemetryMessage.from_raw(
            tag_id="t4", value="RUNNING", source_protocol=SourceProtocol.MQTT, machine_id="m4"
        )
        assert msg.value == "RUNNING"


class TestTelemetryMessageSerialization:
    """Test JSON serialization/deserialization."""

    def test_to_json_roundtrip(self) -> None:
        """Serialized JSON should parse back to an equivalent message."""
        original = TelemetryMessage.from_raw(
            tag_id="temp_01",
            value=72.5,
            unit="°C",
            source_protocol=SourceProtocol.OPCUA,
            machine_id="cnc-01",
            quality=QualityFlag.GOOD,
            timestamp_utc="2025-06-15T12:00:00+00:00",
        )
        json_str = original.to_json()
        restored = TelemetryMessage.model_validate_json(json_str)

        assert restored.tag_id == original.tag_id
        assert restored.value == original.value
        assert restored.unit == original.unit
        assert restored.source_protocol == original.source_protocol
        assert restored.machine_id == original.machine_id
        assert restored.quality == original.quality
        assert restored.timestamp_utc == original.timestamp_utc

    def test_to_json_contains_all_keys(self) -> None:
        """JSON output should contain all required schema keys."""
        msg = TelemetryMessage.from_raw(
            tag_id="x", value=1, source_protocol=SourceProtocol.MODBUS, machine_id="m"
        )
        json_str = msg.to_json()
        for key in ("tag_id", "value", "unit", "source_protocol", "machine_id",
                     "timestamp_utc", "quality"):
            assert key in json_str


class TestSourceProtocolEnum:
    """Test the SourceProtocol enum values."""

    def test_values(self) -> None:
        assert SourceProtocol.OPCUA.value == "opcua"
        assert SourceProtocol.MODBUS.value == "modbus"
        assert SourceProtocol.MQTT.value == "mqtt"


class TestQualityFlagEnum:
    """Test the QualityFlag enum values."""

    def test_values(self) -> None:
        assert QualityFlag.GOOD.value == "good"
        assert QualityFlag.UNCERTAIN.value == "uncertain"
        assert QualityFlag.BAD.value == "bad"
