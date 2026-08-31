"""Centralized configuration loaded from environment variables.

All historian-specific settings (database, Redis, batching, retention)
are read here via pydantic-settings.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class HistorianSettings(BaseSettings):
    """Historian layer settings, loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Database ─────────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql://smi_user:smi_password_placeholder@localhost:5432/smi_db",
        description="PostgreSQL / TimescaleDB connection string",
    )

    # ── Redis ────────────────────────────────────────────────────────────
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )
    redis_channel: str = Field(
        default="smi:telemetry",
        description="Redis pub/sub channel (kept for real-time subscribers)",
    )
    redis_stream_key: str = Field(
        default="smi:telemetry:stream",
        description="Redis Stream key for durable at-least-once delivery",
    )
    redis_consumer_group: str = Field(
        default="historian",
        description="Redis consumer group name for the ingestion worker",
    )
    redis_consumer_name: str = Field(
        default="historian-1",
        description="Consumer name within the group (unique per worker instance)",
    )

    # ── Batching ─────────────────────────────────────────────────────────
    historian_batch_size: int = Field(
        default=500,
        description="Max messages per ingestion batch",
    )
    historian_flush_interval_s: float = Field(
        default=1.0,
        description="Max seconds to wait before flushing a partial batch",
    )

    # ── Context Join ─────────────────────────────────────────────────────
    context_join_interval_s: float = Field(
        default=5.0,
        description="Seconds between context-join resolution cycles",
    )

    # ── General ──────────────────────────────────────────────────────────
    log_level: str = Field(
        default="INFO",
        description="Log level (DEBUG, INFO, WARNING, ERROR)",
    )
