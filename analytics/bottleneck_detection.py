from __future__ import annotations

import datetime
from typing import Optional, List, Dict, Any

from analytics.models import BottleneckResult, MachineUtilization

def detect_bottleneck(
    line_id: str,
    start: datetime.datetime,
    end: datetime.datetime,
    *,
    db_engine: Optional[Any] = None,
    _machine_data: Optional[List[Dict[str, Any]]] = None
) -> BottleneckResult:
    """
    Detect the bottleneck in a production line based on machine cycle times.
    """
    if _machine_data is not None:
        machines_data = _machine_data
    else:
        if db_engine is None:
            raise ValueError("db_engine must be provided if _machine_data is not")
        raise NotImplementedError("Database query not fully implemented yet")
        
    machine_utilizations = []
    
    for m in machines_data:
        machine_id = m['machine_id']
        ideal_cycle = m['ideal_cycle_time_seconds']
        actual_cycle = m['actual_cycle_time_seconds']
        
        if actual_cycle > 0:
            performance_rate = ideal_cycle / actual_cycle
        else:
            performance_rate = 0.0
            
        utilization = MachineUtilization(
            machine_id=machine_id,
            performance_rate=performance_rate,
            ideal_cycle_time_seconds=ideal_cycle,
            actual_cycle_time_seconds=actual_cycle,
            total_count=m.get('total_count', 0),
        )
        machine_utilizations.append(utilization)
        
    if not machine_utilizations:
        return BottleneckResult(
            bottleneck_machine_id="",
            ranked_bottlenecks=[],
            utilization_by_machine=[],
            line_id=line_id,
            start_time=start,
            end_time=end,
            constraining_metric="performance_rate",
        )
        
    bottleneck_machine = min(machine_utilizations, key=lambda u: u.performance_rate)
    sorted_machines = sorted(machine_utilizations, key=lambda u: u.performance_rate)
    ranked_bottlenecks = [m.machine_id for m in sorted_machines]
    
    return BottleneckResult(
        bottleneck_machine_id=bottleneck_machine.machine_id,
        ranked_bottlenecks=ranked_bottlenecks,
        utilization_by_machine=machine_utilizations,
        line_id=line_id,
        start_time=start,
        end_time=end
    )

def validate_on_synthetic() -> dict:
    """
    Validate bottleneck detection on a synthetic 5-machine line.
    """
    synthetic_data = [
        {"machine_id": "machine-01", "ideal_cycle_time_seconds": 30.0, "actual_cycle_time_seconds": 32.0, "total_count": 100},
        {"machine_id": "machine-02", "ideal_cycle_time_seconds": 30.0, "actual_cycle_time_seconds": 31.0, "total_count": 100},
        {"machine_id": "machine-03", "ideal_cycle_time_seconds": 30.0, "actual_cycle_time_seconds": 60.0, "total_count": 50},
        {"machine_id": "machine-04", "ideal_cycle_time_seconds": 30.0, "actual_cycle_time_seconds": 33.0, "total_count": 100},
        {"machine_id": "machine-05", "ideal_cycle_time_seconds": 30.0, "actual_cycle_time_seconds": 29.0, "total_count": 100},
    ]
    
    start_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
    end_time = datetime.datetime.now(datetime.timezone.utc)
    
    result = detect_bottleneck("line-1", start_time, end_time, _machine_data=synthetic_data)
    
    expected_bottleneck = "machine-03"
    identified_bottleneck = result.bottleneck_machine_id
    
    return {
        "correct": identified_bottleneck == expected_bottleneck,
        "identified": identified_bottleneck,
        "expected": expected_bottleneck
    }
