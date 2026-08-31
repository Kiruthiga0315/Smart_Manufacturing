"""OPC UA client connector.

Connects to an OPC UA server, subscribes to configured node IDs, normalizes
readings into TelemetryMessages, and publishes them to the Redis bus.

Security: Certificate-based authentication by default. Anonymous mode is only
allowed when ALLOW_ANONYMOUS_OPCUA=true is explicitly set.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import yaml
from asyncua import Client, ua
from asyncua.common.subscription import DataChangeNotif

from connectivity.config import ConnectivitySettings
from connectivity.logging import get_logger
from connectivity.models import QualityFlag, SourceProtocol, TelemetryMessage
from connectivity.redis_bus import RedisBus
from connectivity.retry import retry_with_backoff

logger = get_logger("opcua_client")


def _load_tag_config(config_path: str = "config/opcua_tags.yaml") -> list[dict[str, Any]]:
    """Load OPC UA tag definitions from a YAML config file."""
    path = Path(config_path)
    if not path.exists():
        logger.error("config_file_not_found", path=str(path))
        return []
    with open(path) as f:
        data = yaml.safe_load(f)
    return data.get("tags", [])


def _ua_status_to_quality(status_code: ua.StatusCode | None) -> QualityFlag:
    """Map an OPC UA StatusCode to our internal quality flag."""
    if status_code is None:
        return QualityFlag.UNCERTAIN
    if status_code.is_good():
        return QualityFlag.GOOD
    if status_code.is_bad():
        return QualityFlag.BAD
    return QualityFlag.UNCERTAIN


class OPCUAConnector:
    """Async OPC UA client with subscription, retry, and normalization."""

    def __init__(self, settings: ConnectivitySettings, redis_bus: RedisBus) -> None:
        self._settings = settings
        self._redis_bus = redis_bus
        self._client: Client | None = None
        self._tags = _load_tag_config()
        self._running = False

    async def _create_client(self) -> Client:
        """Create and configure an OPC UA client instance."""
        client = Client(url=self._settings.opc_ua_endpoint)

        if self._settings.allow_anonymous_opcua:
            logger.warning(
                "anonymous_opcua_enabled",
                msg="Anonymous OPC UA connection — NOT recommended for production",
            )
            await client.set_security_string("")
        else:
            cert_path = self._settings.opc_ua_cert_path
            key_path = self._settings.opc_ua_key_path
            if not cert_path or not key_path:
                raise ValueError(
                    "OPC UA certificate and key paths are required when "
                    "ALLOW_ANONYMOUS_OPCUA is not set to true. "
                    "Set OPC_UA_CERT_PATH and OPC_UA_KEY_PATH, or set "
                    "ALLOW_ANONYMOUS_OPCUA=true for development."
                )
            await client.set_security_string(
                f"Basic256Sha256,SignAndEncrypt,{cert_path},{key_path}"
            )
            logger.info(
                "opcua_security_configured",
                mode="Basic256Sha256,SignAndEncrypt",
                cert=cert_path,
            )

        return client

    async def _connect(self) -> None:
        """Connect to the OPC UA server (used as retry target)."""
        self._client = await self._create_client()
        await self._client.connect()
        logger.info(
            "opcua_connected",
            endpoint=self._settings.opc_ua_endpoint,
        )

    async def _handle_datachange(
        self,
        node: Any,
        val: Any,
        data: DataChangeNotif,
    ) -> None:
        """Callback invoked on OPC UA subscription data changes."""
        node_id_str = node.nodeid.to_string()

        # Find matching tag config
        tag_config = next(
            (t for t in self._tags if t.get("node_id") == node_id_str),
            None,
        )
        tag_id = tag_config["tag_id"] if tag_config else node_id_str
        unit = tag_config.get("unit") if tag_config else None

        quality = _ua_status_to_quality(
            data.monitored_item.Value.StatusCode if data.monitored_item else None
        )

        message = TelemetryMessage.from_raw(
            tag_id=tag_id,
            value=val,
            unit=unit,
            source_protocol=SourceProtocol.OPCUA,
            machine_id=self._settings.opcua_machine_id,
            quality=quality,
        )

        logger.info(
            "opcua_datachange",
            tag_id=tag_id,
            value=val,
            quality=quality.value,
        )
        await self._redis_bus.publish(message)

    async def _subscribe_to_tags(self) -> None:
        """Create a subscription to all configured OPC UA nodes."""
        if not self._client:
            return

        if not self._tags:
            logger.warning("no_opcua_tags_configured")
            return

        handler = self
        subscription = await self._client.create_subscription(
            period=self._settings.poll_interval_ms,
            handler=handler,
        )

        for tag in self._tags:
            node_id = tag["node_id"]
            try:
                node = self._client.get_node(node_id)
                await subscription.subscribe_data_change(node)
                logger.info("opcua_subscribed", node_id=node_id, tag_id=tag.get("tag_id"))
            except Exception as exc:
                logger.error(
                    "opcua_subscribe_error",
                    node_id=node_id,
                    error=str(exc),
                )

    # asyncua subscription handler interface
    async def datachange_notification(
        self, node: Any, val: Any, data: DataChangeNotif
    ) -> None:
        """Called by asyncua when a subscribed value changes."""
        await self._handle_datachange(node, val, data)

    async def run(self) -> None:
        """Main loop: connect, subscribe, and stay alive with retries."""
        self._running = True
        logger.info("opcua_connector_starting", endpoint=self._settings.opc_ua_endpoint)

        while self._running:
            try:
                await retry_with_backoff(
                    self._connect,
                    protocol="opcua",
                )
                await self._subscribe_to_tags()

                # Keep alive until disconnected
                while self._running:
                    await asyncio.sleep(1)

            except Exception as exc:
                logger.error(
                    "opcua_connection_lost",
                    error=str(exc),
                    error_type=type(exc).__name__,
                )
                if self._client:
                    try:
                        await self._client.disconnect()
                    except Exception:
                        pass
                    self._client = None

                if not self._running:
                    break

                # Outer retry loop will reconnect via retry_with_backoff
                await asyncio.sleep(1)

    async def stop(self) -> None:
        """Gracefully shut down the connector."""
        self._running = False
        if self._client:
            try:
                await self._client.disconnect()
            except Exception:
                pass
            self._client = None
        logger.info("opcua_connector_stopped")
