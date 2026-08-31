"""SQLAlchemy 2.0 ORM models for the historian schema.

These models define the relational structure used by Alembic for schema
management. Note: hypertable conversion, continuous aggregates, and
retention policies are handled in raw SQL migrations, not here.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all historian ORM models."""
    pass

class Line(Base):
    __tablename__ = "lines"

    line_id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    plant_id: Mapped[str] = mapped_column(Text, nullable=False)

class Machine(Base):
    __tablename__ = "machines"

    machine_id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    line_id: Mapped[str] = mapped_column(Text, ForeignKey("lines.line_id"), nullable=False)
    machine_type: Mapped[str] = mapped_column(Text, nullable=False)

class Shift(Base):
    __tablename__ = "shifts"

    shift_id: Mapped[str] = mapped_column(Text, primary_key=True)
    line_id: Mapped[str] = mapped_column(Text, ForeignKey("lines.line_id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    operator_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

class Product(Base):
    __tablename__ = "products"

    sku: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    target_cycle_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

class Batch(Base):
    __tablename__ = "batches"

    batch_id: Mapped[str] = mapped_column(Text, primary_key=True)
    sku: Mapped[str] = mapped_column(Text, ForeignKey("products.sku"), nullable=False)
    line_id: Mapped[str] = mapped_column(Text, ForeignKey("lines.line_id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    planned_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

class RawReading(Base):
    __tablename__ = "raw_readings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tag_id: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_protocol: Mapped[str] = mapped_column(Text, nullable=False)
    machine_id: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    quality: Mapped[str] = mapped_column(Text, nullable=False, server_default='good')

class ReadingContext(Base):
    __tablename__ = "reading_context"

    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    machine_id: Mapped[str] = mapped_column(Text, primary_key=True)
    shift_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("shifts.shift_id"), nullable=True)
    batch_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("batches.batch_id"), nullable=True)

class AnomalyEventRecord(Base):
    __tablename__ = "anomaly_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    machine_id: Mapped[str] = mapped_column(Text, nullable=False)
    tag_id: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    raw_value: Mapped[float] = mapped_column(Float, nullable=False)
