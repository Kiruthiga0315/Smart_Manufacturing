"""MQTT subscriber connector.

Subscribes to a configurable topic pattern on an MQTT broker, parses incoming
JSON payloads into TelemetryMessages, and publishes them to the Redis bus.

Uses paho-mqtt with QoS 1 and automatic reconnection.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import paho.mqtt.client as paho_mqtt

from connectivity.config import ConnectivitySettings
from connectivity.logging import get_logger
from connectivity.models import QualityFlag, SourceProtocol, TelemetryMessage
from connectivity.redis_bus import RedisBus

logger = get_logger("mqtt_client")


def _parse_mqtt_payload(payload: bytes, topic: str) -> TelemetryMessage | None:
    """Parse a raw MQTT JSON payload into a TelemetryMessage.

    Expected JSON structure (flexible — missing fields get defaults):
    {
        "tag_id": "temperature_01",
        "value": 72.5,
        "unit": "°C",
        "machine_id": "line-1-press",
        "quality": "good",
        "timestamp_utc": "2025-01-01T00:00:00+00:00"
    }
    """
    try:
        data: dict[str, Any] = json.loads(payload.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.error(
            "mqtt_payload_parse_error",
            topic=topic,
            error=str(exc),
            raw_payload=payload[:200].decode("utf-8", errors="replace"),
        )
        return None

    # Extract tag_id — fall back to topic if not present
    tag_id = data.get("tag_id", topic)

    # Extract value — required
    if "value" not in data:
        logger.error("mqtt_payload_missing_value", topic=topic, payload=data)
        return None

    quality_str = data.get("quality", "good")
    try:
        quality = QualityFlag(quality_str)
    except ValueError:
        quality = QualityFlag.UNCERTAIN

    return TelemetryMessage.from_raw(
        tag_id=tag_id,
        value=data["value"],
        unit=data.get("unit"),
        source_protocol=SourceProtocol.MQTT,
        machine_id=data.get("machine_id", "mqtt-unknown"),
        quality=quality,
        timestamp_utc=data.get("timestamp_utc"),
    )


class MQTTConnector:
    """MQTT subscriber with QoS 1, auto-reconnect, and payload normalization."""

    def __init__(self, settings: ConnectivitySettings, redis_bus: RedisBus) -> None:
        self._settings = settings
        self._redis_bus = redis_bus
        self._client: paho_mqtt.Client | None = None
        self._running = False
        self._loop: asyncio.AbstractEventLoop | None = None

    def _on_connect(
        self,
        client: paho_mqtt.Client,
        userdata: Any,
        flags: Any,
        rc: int,
        properties: Any = None,
    ) -> None:
        """Callback when MQTT connection is established."""
        if rc == 0:
            logger.info(
                "mqtt_connected",
                broker=self._settings.mqtt_broker_host,
                port=self._settings.mqtt_broker_port,
            )
            # Subscribe on every connect/reconnect
            client.subscribe(self._settings.mqtt_topic_pattern, qos=1)
            logger.info(
                "mqtt_subscribed",
                topic_pattern=self._settings.mqtt_topic_pattern,
                qos=1,
            )
        else:
            logger.error("mqtt_connect_failed", return_code=rc)

    def _on_disconnect(
        self,
        client: paho_mqtt.Client,
        userdata: Any,
        rc: int,
        properties: Any = None,
    ) -> None:
        """Callback when MQTT connection is lost."""
        if rc != 0:
            logger.warning(
                "connection_degraded",
                protocol="mqtt",
                reason="unexpected_disconnect",
                return_code=rc,
            )
        else:
            logger.info("mqtt_disconnected")

    def _on_message(
        self,
        client: paho_mqtt.Client,
        userdata: Any,
        msg: paho_mqtt.MQTTMessage,
    ) -> None:
        """Callback when a message arrives on a subscribed topic."""
        message = _parse_mqtt_payload(msg.payload, msg.topic)
        if message is None:
            return

        logger.info(
            "mqtt_message_received",
            topic=msg.topic,
            tag_id=message.tag_id,
            value=message.value,
        )

        # Schedule the async publish in the event loop
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._redis_bus.publish(message),
                self._loop,
            )

    async def run(self) -> None:
        """Main loop: connect to MQTT broker and process messages."""
        self._running = True
        self._loop = asyncio.get_running_loop()

        logger.info(
            "mqtt_connector_starting",
            broker=self._settings.mqtt_broker_host,
            port=self._settings.mqtt_broker_port,
            topic=self._settings.mqtt_topic_pattern,
        )

        self._client = paho_mqtt.Client(
            callback_api_version=paho_mqtt.CallbackAPIVersion.VERSION2,
            protocol=paho_mqtt.MQTTv311,
        )

        # Set credentials if provided
        if self._settings.mqtt_user:
            self._client.username_pw_set(
                self._settings.mqtt_user,
                self._settings.mqtt_password,
            )

        # Set callbacks
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

        # Enable auto-reconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=60)

        try:
            self._client.connect(
                self._settings.mqtt_broker_host,
                self._settings.mqtt_broker_port,
                keepalive=60,
            )
        except Exception as exc:
            logger.error(
                "mqtt_initial_connect_failed",
                error=str(exc),
                error_type=type(exc).__name__,
            )

        # Start the paho network loop in a background thread
        self._client.loop_start()

        # Keep alive until stopped
        try:
            while self._running:
                await asyncio.sleep(1)
        finally:
            self._client.loop_stop()

    async def stop(self) -> None:
        """Gracefully shut down the MQTT connector."""
        self._running = False
        if self._client:
            self._client.disconnect()
            self._client = None
        logger.info("mqtt_connector_stopped")
