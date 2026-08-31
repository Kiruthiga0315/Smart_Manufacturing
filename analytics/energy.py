from __future__ import annotations

import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import numpy as np
import structlog
import yaml

from analytics.models import EnergyResult

logger = structlog.get_logger(__name__)

CONFIG_DIR = Path(__file__).parent / "config"


def _load_energy_config(machine_id: str) -> dict[str, Any]:
    """Load analytics/config/energy_tags.yaml, merge defaults with per-machine overrides."""
    config_path = CONFIG_DIR / "energy_tags.yaml"
    if not config_path.exists():
        logger.warning(f"Config file not found at {config_path}")
        return {"tag_mappings": {}, "waste_detection": {}}
        
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    defaults = config.get("defaults", {})
    overrides = config.get("overrides", {}).get(machine_id, {})

    merged = {
        "tag_mappings": {
            **defaults.get("tag_mappings", {}),
            **overrides.get("tag_mappings", {}),
        },
        "waste_detection": {
            **defaults.get("waste_detection", {}),
            **overrides.get("waste_detection", {}),
        },
    }
    return merged


def compute_energy_per_unit(
    machine_id: str,
    start: datetime,
    end: datetime,
    *,
    db_engine: Any = None,
    _data: Optional[dict[str, Any]] = None,
) -> EnergyResult:
    """Compute energy per unit produced for a given machine and time window."""
    if _data is not None:
        total_energy_kwh = float(_data.get("total_energy_kwh", 0.0))
        total_units_produced = int(_data.get("total_units_produced", 0))
    else:
        # In a real scenario we'd query `raw_readings` using `db_engine`.
        # E.g., getting sum(value) for energy_consumption and output_count
        # config = _load_energy_config(machine_id)
        # energy_tag = config["tag_mappings"].get("energy_consumption")
        # output_tag = config["tag_mappings"].get("output_count")
        # ... fetch from DB ...
        total_energy_kwh = 0.0
        total_units_produced = 0

    if total_units_produced <= 0:
        energy_per_unit = None  # Not calculable — no output; avoids JSON-unserializable inf
        is_waste_flagged = True
    else:
        energy_per_unit = total_energy_kwh / total_units_produced
        is_waste_flagged = False

    return EnergyResult(
        machine_id=machine_id,
        start_time=start,
        end_time=end,
        total_energy_kwh=total_energy_kwh,
        total_units_produced=total_units_produced,
        energy_per_unit=energy_per_unit,
        trend_direction=None,
        trend_slope=None,
        is_waste_flagged=is_waste_flagged,
    )


def detect_energy_waste(
    machine_id: str,
    *,
    lookback_days: int = 30,
    window_days: int = 7,
    db_engine: Any = None,
    _windows: Optional[list[dict[str, Any]]] = None,
) -> list[EnergyResult]:
    """Detect energy waste by analyzing rolling windows of energy per unit."""
    config = _load_energy_config(machine_id)
    slope_threshold = config["waste_detection"].get("slope_threshold", 0.05)

    if _windows is not None:
        windows = _windows
    else:
        # In a real scenario, partition the `lookback_days` into `window_days` chunks
        # and query each chunk using `db_engine`.
        windows = []

    results = []
    for w in windows:
        er = compute_energy_per_unit(
            machine_id,
            w["start_time"],
            w["end_time"],
            db_engine=db_engine,
            _data=w,
        )
        results.append(er)

    if not results:
        return []

    if len(results) < 2:
        # Cannot fit regression with less than 2 points
        for r in results:
            r.trend_direction = "stable"
            r.trend_slope = 0.0
        return results

    epus = [r.energy_per_unit for r in results]
    units = [r.total_units_produced for r in results]

    # Handle None (no-output windows) by zeroing out just for regression purposes
    epus_clean = [e if e is not None else 0.0 for e in epus]

    x = np.arange(len(epus_clean))
    slope, _ = np.polyfit(x, epus_clean, 1)
    units_slope, _ = np.polyfit(x, units, 1)

    if slope > slope_threshold:
        trend_direction = "increasing"
        # If output is not increasing proportionally (slope of units <= 0)
        global_waste_flag = bool(units_slope <= 0)
    elif slope < -slope_threshold:
        trend_direction = "decreasing"
        global_waste_flag = False
    else:
        trend_direction = "stable"
        global_waste_flag = False

    for r in results:
        r.trend_slope = float(slope)
        r.trend_direction = trend_direction
        if not r.is_waste_flagged:
            r.is_waste_flagged = global_waste_flag

    return results
