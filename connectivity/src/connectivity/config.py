"""Centralized configuration loaded from environment variables.

All environment-specific values (IPs, ports, credentials, paths) are read here
and nowhere else. No defaults that could accidentally point at real hardware.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConnectivitySettings(BaseSettings):
    """Settings for the connectivity layer, loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── OPC UA ───────────────────────────────────────────────────────────
    opc_ua_endpoint: str = Field(
        description="OPC UA server endpoint URL, e.g. opc.tcp://host:4840",
    )
    opc_ua_cert_path: str = Field(
        default="",
        description="Path to the OPC UA client certificate (.der)",
    )
    opc_ua_key_path: str = Field(
        default="",
        description="Path to the OPC UA client private key (.pem)",
    )
    allow_anonymous_opcua: bool = Field(
        default=False,
        description="Allow anonymous OPC UA connections (not recommended for production)",
    )
    opcua_machine_id: str = Field(
        default="opcua-default",
        description="Machine identifier for OPC UA telemetry messages",
    )

    # ── Modbus TCP ───────────────────────────────────────────────────────
    modbus_host: str = Field(
        description="Modbus TCP slave host address",
    )
    modbus_port: int = Field(
        default=502,
        description="Modbus TCP slave port",
    )
    modbus_machine_id: str = Field(
        default="modbus-default",
        description="Machine identifier for Modbus telemetry messages",
    )

    # ── MQTT ─────────────────────────────────────────────────────────────
    mqtt_broker_host: str = Field(
        default="localhost",
        description="MQTT broker hostname",
    )
    mqtt_broker_port: int = Field(
        default=1883,
        description="MQTT broker port",
    )
    mqtt_topic_pattern: str = Field(
        default="factory/+/sensor/#",
        description="MQTT topic subscription pattern",
    )
    mqtt_user: str = Field(
        default="",
        description="MQTT username (leave empty for anonymous)",
    )
    mqtt_password: str = Field(
        default="",
        description="MQTT password (leave empty for anonymous)",
    )

    # ── Redis ────────────────────────────────────────────────────────────
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )
    redis_channel: str = Field(
        default="smi:telemetry",
        description="Redis pub/sub channel for normalized telemetry",
    )

    # ── General ──────────────────────────────────────────────────────────
    poll_interval_ms: int = Field(
        default=1000,
        description="Default poll interval in milliseconds for OPC UA and Modbus",
    )
