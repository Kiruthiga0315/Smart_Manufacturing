"""Pydantic result models for every analytics function.

These models are the contract between the analytics layer and the API layer.
Every analytics function returns one of these models — never raw dicts or
prints to console.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# OEE
# ---------------------------------------------------------------------------

class OEEResult(BaseModel):
    """Result of an OEE computation for a single machine in a time window."""

    machine_id: str
    start_time: datetime
    end_time: datetime
    shift_id: Optional[str] = None
    batch_id: Optional[str] = None

    planned_production_time_seconds: float = Field(
        ..., description="Shift duration minus configured planned downtime exclusions (seconds)"
    )
    run_time_seconds: float = Field(
        ..., description="Time the machine was in 'running' state (seconds)"
    )
    ideal_cycle_time_seconds: float = Field(
        ..., description="Ideal cycle time per part (seconds)"
    )
    total_count: int = Field(..., description="Total parts produced")
    good_count: int = Field(..., description="Parts that passed quality inspection")

    availability: float = Field(..., ge=0.0, le=1.0)
    performance: float = Field(..., ge=0.0)
    quality: float = Field(..., ge=0.0, le=1.0)
    oee: float = Field(..., ge=0.0)
    has_data: bool = Field(True, description="Indicates if underlying readings existed for the queried scope")


# ---------------------------------------------------------------------------
# Quality Prediction
# ---------------------------------------------------------------------------

class FeatureContribution(BaseModel):
    """A single feature's contribution to the prediction."""

    feature: str
    importance: float


class QualityPrediction(BaseModel):
    """Defect probability prediction for a single part/process observation."""

    defect_probability: float = Field(..., ge=0.0, le=1.0)
    top_features: list[FeatureContribution] = Field(
        default_factory=list,
        description="Top contributing features ranked by importance",
    )
    model_version: str = "0.1.0-synthetic"
    has_data: bool = Field(True, description="Indicates if underlying telemetry existed for this batch")


class QualityModelMetrics(BaseModel):
    """Evaluation metrics from the quality prediction model."""

    precision: float
    recall: float
    f1: float
    confusion_matrix: list[list[int]] = Field(
        ..., description="[[TN, FP], [FN, TP]]"
    )
    dataset_type: str = "synthetic"
    train_size: int
    test_size: int


# ---------------------------------------------------------------------------
# Anomaly Detection
# ---------------------------------------------------------------------------

class AnomalyEvent(BaseModel):
    """A single anomalous reading detected by the anomaly model."""

    machine_id: str
    tag_id: str
    timestamp: datetime
    anomaly_score: float
    raw_value: float
    is_anomaly: bool = True


class AnomalyEvaluationMetrics(BaseModel):
    """Evaluation metrics for the anomaly detector on synthetic data."""

    detection_rate: float = Field(..., description="True positive rate (recall)")
    false_positive_rate: float
    total_normal: int
    total_anomalous: int
    detected_anomalies: int
    false_positives: int


# ---------------------------------------------------------------------------
# Bottleneck Detection
# ---------------------------------------------------------------------------

class MachineUtilization(BaseModel):
    """Utilization metrics for a single machine."""

    machine_id: str
    ideal_cycle_time_seconds: float
    actual_cycle_time_seconds: float
    performance_rate: float = Field(
        ..., description="ideal_cycle_time / actual_cycle_time — lower means slower"
    )
    total_count: int


class BottleneckResult(BaseModel):
    """Result of bottleneck detection for a production line."""

    line_id: str
    start_time: datetime
    end_time: datetime
    bottleneck_machine_id: str = Field(
        ..., description="Machine with the lowest performance rate"
    )
    ranked_bottlenecks: list[str] = Field(
        default_factory=list,
        description="List of machine IDs ordered from worst bottleneck to best"
    )
    utilization_by_machine: list[MachineUtilization]
    constraining_metric: str = "performance_rate"
    has_data: bool = Field(True, description="Indicates if production data existed for the line")


# ---------------------------------------------------------------------------
# Energy Analytics
# ---------------------------------------------------------------------------

class EnergyResult(BaseModel):
    """Energy efficiency metrics for a single machine."""

    machine_id: str
    start_time: datetime
    end_time: datetime
    total_energy_kwh: float
    total_units_produced: int
    energy_per_unit: Optional[float] = Field(
        None, description="kWh per unit produced; None when no units were produced"
    )
    trend_direction: Optional[str] = Field(
        None, description="'increasing', 'decreasing', or 'stable'"
    )
    trend_slope: Optional[float] = Field(
        None, description="Linear regression slope of energy_per_unit over time windows"
    )
    is_waste_flagged: bool = Field(
        False,
        description="True if energy_per_unit trending up without output increase",
    )
    has_data: bool = Field(True, description="Indicates if power readings existed for the queried scope")
