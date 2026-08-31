"""Connectivity layer entrypoint.

Launches all three protocol connectors (OPC UA, Modbus TCP, MQTT) as
concurrent asyncio tasks and publishes normalized telemetry to Redis.

Usage:
    python -m connectivity.main
"""

from __future__ import annotations

import asyncio
import signal

from connectivity.config import ConnectivitySettings
from connectivity.logging import configure_logging, get_logger
from connectivity.modbus_client import ModbusConnector
from connectivity.mqtt_client import MQTTConnector
from connectivity.opcua_client import OPCUAConnector
from connectivity.redis_bus import RedisBus

logger = get_logger("main")


async def main() -> None:
    """Start all connectivity services."""
    configure_logging()

    logger.info("connectivity_layer_starting")

    # Load configuration from environment
    settings = ConnectivitySettings()

    # Initialize Redis bus
    redis_bus = RedisBus(
        redis_url=settings.redis_url,
        channel=settings.redis_channel,
    )
    await redis_bus.connect()

    # Initialize connectors
    opcua_connector = OPCUAConnector(settings, redis_bus)
    modbus_connector = ModbusConnector(settings, redis_bus)
    mqtt_connector = MQTTConnector(settings, redis_bus)

    # Graceful shutdown handler
    shutdown_event = asyncio.Event()

    def _signal_handler() -> None:
        logger.info("shutdown_signal_received")
        shutdown_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _signal_handler)

    # Launch all connectors concurrently
    tasks = [
        asyncio.create_task(opcua_connector.run(), name="opcua"),
        asyncio.create_task(modbus_connector.run(), name="modbus"),
        asyncio.create_task(mqtt_connector.run(), name="mqtt"),
    ]

    logger.info(
        "all_connectors_launched",
        protocols=["opcua", "modbus", "mqtt"],
    )

    # Wait for shutdown signal
    await shutdown_event.wait()

    # Graceful shutdown
    logger.info("shutting_down_connectors")
    await opcua_connector.stop()
    await modbus_connector.stop()
    await mqtt_connector.stop()

    for task in tasks:
        task.cancel()

    await asyncio.gather(*tasks, return_exceptions=True)
    await redis_bus.close()

    logger.info("connectivity_layer_stopped")


if __name__ == "__main__":
    asyncio.run(main())
