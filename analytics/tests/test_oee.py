from __future__ import annotations

import pytest
from datetime import datetime

from analytics.oee import compute_oee, _load_oee_config

def test_compute_oee_standard():
    start = datetime(2026, 1, 1, 8, 0, 0)
    end = datetime(2026, 1, 1, 16, 0, 0)
    
    _data = {
        "run_time_seconds": 24000,
        "planned_production_time_seconds": 27000,
        "ideal_cycle_time_seconds": 30,
        "total_count": 700,
        "good_count": 665
    }
    
    result = compute_oee("M1", start, end, _data=_data)
    
    assert abs(result.availability - 0.888889) < 0.001
    assert abs(result.performance - 0.875) < 0.001
    assert abs(result.quality - 0.950) < 0.001
    assert abs(result.oee - 0.738889) < 0.001

def test_compute_oee_zero_total_count():
    start = datetime(2026, 1, 1, 8, 0, 0)
    end = datetime(2026, 1, 1, 16, 0, 0)
    
    _data = {
        "run_time_seconds": 24000,
        "planned_production_time_seconds": 27000,
        "ideal_cycle_time_seconds": 30,
        "total_count": 0,
        "good_count": 0
    }
    
    result = compute_oee("M1", start, end, _data=_data)
    
    assert result.quality == 0.0
    assert result.oee == 0.0

def test_compute_oee_zero_run_time():
    start = datetime(2026, 1, 1, 8, 0, 0)
    end = datetime(2026, 1, 1, 16, 0, 0)
    
    _data = {
        "run_time_seconds": 0,
        "planned_production_time_seconds": 27000,
        "ideal_cycle_time_seconds": 30,
        "total_count": 0,
        "good_count": 0
    }
    
    result = compute_oee("M1", start, end, _data=_data)
    
    assert result.availability == 0.0
    assert result.performance == 0.0
    assert result.oee == 0.0

def test_compute_oee_perfect():
    start = datetime(2026, 1, 1, 8, 0, 0)
    end = datetime(2026, 1, 1, 16, 0, 0)
    
    _data = {
        "run_time_seconds": 27000,
        "planned_production_time_seconds": 27000,
        "ideal_cycle_time_seconds": 30,
        "total_count": 900,
        "good_count": 900
    }
    
    result = compute_oee("M1", start, end, _data=_data)
    
    assert result.availability == 1.0
    assert result.performance == 1.0
    assert result.quality == 1.0
    assert result.oee == 1.0

def test_load_oee_config():
    config = _load_oee_config("M1")
    assert isinstance(config, dict)
