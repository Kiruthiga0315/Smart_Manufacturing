"""Modbus TCP client connector.

Connects to a Modbus slave, polls configured holding registers, decodes values
based on configured data types, normalizes into TelemetryMessages, and publishes
to the Redis bus.
"""

from __future__ import annotations

import asyncio
import struct
from pathlib import Path
from typing import Any

import yaml
from pymodbus.client import AsyncModbusTcpClient

from connectivity.config import ConnectivitySettings
from connectivity.logging import get_logger
from connectivity.models import QualityFlag, SourceProtocol, TelemetryMessage
from connectivity.redis_bus import RedisBus
from connectivity.retry import retry_with_backoff

logger = get_logger("modbus_client")


def _load_register_config(
    config_path: str = "config/modbus_registers.yaml",
) -> list[dict[str, Any]]:
    """Load Modbus register definitions from a YAML config file."""
    path = Path(config_path)
    if not path.exists():
        logger.error("config_file_not_found", path=str(path))
        return []
    with open(path) as f:
        data = yaml.safe_load(f)
    return data.get("registers", [])


def decode_register_value(
    registers: list[int],
    data_type: str,
) -> float | int:
    """Decode raw Modbus register(s) into the specified data type.

    Args:
        registers: Raw 16-bit register values.
        data_type: One of 'int16', 'int32', 'float32'.

    Returns:
        Decoded numeric value.
    """
    if data_type == "int16":
        return registers[0] if registers[0] < 32768 else registers[0] - 65536

    if data_type == "int32":
        if len(registers) < 2:
            raise ValueError("int32 requires 2 registers")
        raw = (registers[0] << 16) | registers[1]
        if raw >= 2**31:
            raw -= 2**32
        return raw

    if data_type == "float32":
        if len(registers) < 2:
            raise ValueError("float32 requires 2 registers")
        raw_bytes = struct.pack(">HH", registers[0], registers[1])
        return round(struct.unpack(">f", raw_bytes)[0], 4)

    raise ValueError(f"Unsupported data_type: {data_type}")


def _register_count_for_type(data_type: str) -> int:
    """Return the number of 16-bit registers needed for a given data type."""
    if data_type == "int16":
        return 1
    if data_type in ("int32", "float32"):
        return 2
    raise ValueError(f"Unsupported data_type: {data_type}")


class ModbusConnector:
    """Async Modbus TCP client with polling, retry, and normalization."""

    def __init__(self, settings: ConnectivitySettings, redis_bus: RedisBus) -> None:
        self._settings = settings
        self._redis_bus = redis_bus
        self._client: AsyncModbusTcpClient | None = None
        self._registers = _load_register_config()
        self._running = False

    async def _connect(self) -> None:
        """Connect to the Modbus TCP slave (used as retry target)."""
        self._client = AsyncModbusTcpClient(
            host=self._settings.modbus_host,
            port=self._settings.modbus_port,
        )
        connected = await self._client.connect()
        if not connected:
            raise ConnectionError(
                f"Failed to connect to Modbus at "
                f"{self._settings.modbus_host}:{self._settings.modbus_port}"
            )
        logger.info(
            "modbus_connected",
            host=self._settings.modbus_host,
            port=self._settings.modbus_port,
        )

    async def _read_register(self, register_config: dict[str, Any]) -> TelemetryMessage | None:
        """Read a single register (or pair) and return a normalized message."""
        if not self._client or not self._client.connected:
            raise ConnectionError("Modbus client not connected")

        address = register_config["address"]
        data_type = register_config["data_type"]
        tag_id = register_config["tag_id"]
        unit = register_config.get("unit")
        count = _register_count_for_type(data_type)

        try:
            result = await self._client.read_holding_registers(address=address, count=count)
            if result.isError():
                logger.error(
                    "modbus_read_error",
                    tag_id=tag_id,
                    address=address,
                    error=str(result),
                )
                return TelemetryMessage.from_raw(
                    tag_id=tag_id,
                    value=0,
                    unit=unit,
                    source_protocol=SourceProtocol.MODBUS,
                    machine_id=self._settings.modbus_machine_id,
                    quality=QualityFlag.BAD,
                )

            value = decode_register_value(result.registers, data_type)

            return TelemetryMessage.from_raw(
                tag_id=tag_id,
                value=value,
                unit=unit,
                source_protocol=SourceProtocol.MODBUS,
                machine_id=self._settings.modbus_machine_id,
                quality=QualityFlag.GOOD,
            )

        except Exception as exc:
            logger.error(
                "modbus_read_exception",
                tag_id=tag_id,
                address=address,
                error=str(exc),
                error_type=type(exc).__name__,
            )
            return None

    async def _poll_all_registers(self) -> None:
        """Poll all configured registers and publish normalized messages."""
        for register_config in self._registers:
            message = await self._read_register(register_config)
            if message:
                logger.info(
                    "modbus_read",
                    tag_id=message.tag_id,
                    value=message.value,
                    quality=message.quality.value,
                )
                await self._redis_bus.publish(message)

    async def run(self) -> None:
        """Main loop: connect, poll registers, retry on failure."""
        self._running = True
        poll_interval = self._settings.poll_interval_ms / 1000.0
        logger.info(
            "modbus_connector_starting",
            host=self._settings.modbus_host,
            port=self._settings.modbus_port,
        )

        while self._running:
            try:
                await retry_with_backoff(
                    self._connect,
                    protocol="modbus",
                )

                while self._running:
                    await self._poll_all_registers()
                    await asyncio.sleep(poll_interval)

            except Exception as exc:
                logger.error(
                    "modbus_connection_lost",
                    error=str(exc),
                    error_type=type(exc).__name__,
                )
                if self._client:
                    self._client.close()
                    self._client = None

                if not self._running:
                    break

                await asyncio.sleep(1)

    async def stop(self) -> None:
        """Gracefully shut down the connector."""
        self._running = False
        if self._client:
            self._client.close()
            self._client = None
        logger.info("modbus_connector_stopped")
