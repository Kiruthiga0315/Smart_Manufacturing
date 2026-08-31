"""Common internal message format for all protocol connectors.

Every connector (OPC UA, Modbus, MQTT) normalizes raw reads into a
TelemetryMessage before publishing to the Redis bus.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Union

from pydantic import BaseModel, Field


class SourceProtocol(str, Enum):
    """Protocol that produced the telemetry reading."""

    OPCUA = "opcua"
    MODBUS = "modbus"
    MQTT = "mqtt"


class QualityFlag(str, Enum):
    """Signal quality indicator."""

    GOOD = "good"
    UNCERTAIN = "uncertain"
    BAD = "bad"


class TelemetryMessage(BaseModel):
    """Normalized telemetry message — the single schema every connector emits.

    This is the contract between the connectivity layer and all downstream
    consumers (historian, analytics, API).
    """

    tag_id: str = Field(description="Unique identifier for the data point / signal")
    value: Union[float, int, bool, str] = Field(description="The reading value")
    unit: str | None = Field(default=None, description="Engineering unit (e.g. °C, bar, rpm)")
    source_protocol: SourceProtocol = Field(description="Protocol that produced this reading")
    machine_id: str = Field(description="Identifier of the source machine / equipment")
    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO 8601 timestamp in UTC",
    )
    quality: QualityFlag = Field(
        default=QualityFlag.GOOD,
        description="Signal quality flag",
    )

    def to_json(self) -> str:
        """Serialize to JSON string for Redis publishing."""
        return self.model_dump_json()

    @classmethod
    def from_raw(
        cls,
        *,
        tag_id: str,
        value: Union[float, int, bool, str],
        source_protocol: SourceProtocol,
        machine_id: str,
        unit: str | None = None,
        quality: QualityFlag = QualityFlag.GOOD,
        timestamp_utc: str | None = None,
    ) -> TelemetryMessage:
        """Factory method for building a message from raw connector data."""
        return cls(
            tag_id=tag_id,
            value=value,
            unit=unit,
            source_protocol=source_protocol,
            machine_id=machine_id,
            timestamp_utc=timestamp_utc or datetime.now(timezone.utc).isoformat(),
            quality=quality,
        )
