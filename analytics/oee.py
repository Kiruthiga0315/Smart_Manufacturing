from __future__ import annotations

import yaml
from pathlib import Path
from typing import Optional, Any
from datetime import datetime

from analytics.models import OEEResult

CONFIG_PATH = Path(__file__).parent / "config" / "oee_definitions.yaml"

def _load_oee_config(machine_id: str) -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)
    
    defaults = config.get("defaults", {})
    overrides = config.get("overrides", {}).get(machine_id, {})
    
    merged = defaults.copy()
    merged.update(overrides)
    
    return merged

def compute_oee(
    machine_id: str,
    start: datetime,
    end: datetime,
    *,
    shift_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    db_engine: Any = None,
    _data: Optional[dict[str, Any]] = None,
    has_data: bool = True
) -> OEEResult:
    
    config = _load_oee_config(machine_id)
    
    if _data is not None:
        run_time_seconds = float(_data.get("run_time_seconds", 0.0))
        planned_production_time_seconds = float(_data.get("planned_production_time_seconds", 0.0))
        ideal_cycle_time_seconds = float(_data.get("ideal_cycle_time_seconds", 0.0))
        total_count = int(_data.get("total_count", 0))
        good_count = int(_data.get("good_count", 0))
    else:
        # DB querying would go here
        run_time_seconds = 0.0
        planned_production_time_seconds = 0.0
        ideal_cycle_time_seconds = 0.0
        total_count = 0
        good_count = 0
    
    availability = 0.0
    if planned_production_time_seconds > 0:
        availability = run_time_seconds / planned_production_time_seconds

    performance = 0.0
    if run_time_seconds > 0:
        performance = (ideal_cycle_time_seconds * total_count) / run_time_seconds

    quality = 0.0
    if total_count > 0:
        quality = good_count / total_count
        
    oee = availability * performance * quality

    if not has_data:
        run_time_seconds = 0.0
        planned_production_time_seconds = 0.0
        ideal_cycle_time_seconds = 0.0
        total_count = 0
        good_count = 0
        availability = 0.0
        performance = 0.0
        quality = 0.0
        oee = 0.0


    return OEEResult(
        machine_id=machine_id,
        start_time=start,
        end_time=end,
        shift_id=shift_id,
        batch_id=batch_id,
        planned_production_time_seconds=planned_production_time_seconds,
        run_time_seconds=run_time_seconds,
        ideal_cycle_time_seconds=ideal_cycle_time_seconds,
        total_count=total_count,
        good_count=good_count,
        availability=availability,
        performance=performance,
        quality=quality,
        oee=oee,
        has_data=has_data
    )

def compute_oee_by_shift(shift_id: str, db_engine: Any = None) -> list[OEEResult]:
    return []

def compute_oee_by_line(line_id: str, start: datetime, end: datetime, db_engine: Any = None) -> list[OEEResult]:
    return []
