from __future__ import annotations

import datetime
from analytics.bottleneck_detection import detect_bottleneck, validate_on_synthetic

def test_bottleneck_identifies_slowest_machine():
    res = validate_on_synthetic()
    assert res["correct"] is True
    assert res["identified"] == "machine-03"
    assert res["expected"] == "machine-03"

def test_bottleneck_performance_rates():
    data = [
        {"machine_id": "m1", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 20.0, "total_count": 10},
        {"machine_id": "m2", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 10.0, "total_count": 10},
    ]
    
    start = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2026, 1, 1, 1, tzinfo=datetime.timezone.utc)
    
    result = detect_bottleneck("L1", start, end, _machine_data=data)
    
    assert result.bottleneck_machine_id == "m1"
    
    m1_util = next(u for u in result.utilization_by_machine if u.machine_id == "m1")
    m2_util = next(u for u in result.utilization_by_machine if u.machine_id == "m2")
    
    assert m1_util.performance_rate == 0.5
    assert m2_util.performance_rate == 1.0

def test_all_equal_machines():
    data = [
        {"machine_id": "m1", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 12.0, "total_count": 10},
        {"machine_id": "m2", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 12.0, "total_count": 10},
        {"machine_id": "m3", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 12.0, "total_count": 10},
    ]
    
    start = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2026, 1, 1, 1, tzinfo=datetime.timezone.utc)
    
    result = detect_bottleneck("L1", start, end, _machine_data=data)
    
    assert result.bottleneck_machine_id in ["m1", "m2", "m3"]
    assert len(result.utilization_by_machine) == 3
    for u in result.utilization_by_machine:
        assert u.performance_rate == 10.0 / 12.0

def test_single_machine_line():
    data = [
        {"machine_id": "m1", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 8.0, "total_count": 10},
    ]
    
    start = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2026, 1, 1, 1, tzinfo=datetime.timezone.utc)
    
    result = detect_bottleneck("L1", start, end, _machine_data=data)
    
    assert result.bottleneck_machine_id == "m1"
    assert len(result.utilization_by_machine) == 1
    assert result.utilization_by_machine[0].performance_rate == 10.0 / 8.0

def test_result_structure():
    data = [
        {"machine_id": "m1", "ideal_cycle_time_seconds": 10.0, "actual_cycle_time_seconds": 10.0, "total_count": 10},
    ]
    
    start = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2026, 1, 1, 1, tzinfo=datetime.timezone.utc)
    
    result = detect_bottleneck("L1", start, end, _machine_data=data)
    
    assert result.line_id == "L1"
    assert result.start_time == start
    assert result.end_time == end
    assert hasattr(result, "bottleneck_machine_id")
    assert hasattr(result, "utilization_by_machine")
