from __future__ import annotations

import math
from datetime import datetime, timedelta

from analytics.energy import (
    _load_energy_config,
    compute_energy_per_unit,
    detect_energy_waste,
)


def test_energy_per_unit_basic():
    """100 kWh, 50 units -> energy_per_unit = 2.0"""
    start = datetime(2026, 1, 1)
    end = datetime(2026, 1, 2)
    _data = {"total_energy_kwh": 100.0, "total_units_produced": 50}

    result = compute_energy_per_unit("machine-01", start, end, _data=_data)
    assert result.energy_per_unit == 2.0
    assert not result.is_waste_flagged


def test_energy_per_unit_zero_units():
    """100 kWh, 0 units -> energy_per_unit = None, is_waste_flagged=True"""
    start = datetime(2026, 1, 1)
    end = datetime(2026, 1, 2)
    _data = {"total_energy_kwh": 100.0, "total_units_produced": 0}

    result = compute_energy_per_unit("machine-01", start, end, _data=_data)
    assert result.energy_per_unit is None
    assert result.is_waste_flagged


def test_waste_detection_increasing():
    """5 windows where EPU increases from 2.0 to 4.0 while output stays constant."""
    windows = []
    base_time = datetime(2026, 1, 1)
    for i in range(5):
        windows.append(
            {
                "start_time": base_time + timedelta(days=i * 7),
                "end_time": base_time + timedelta(days=(i + 1) * 7),
                "total_energy_kwh": 200.0 + (i * 50.0),
                "total_units_produced": 100,
            }
        )
    results = detect_energy_waste("machine-01", _windows=windows)
    
    assert len(results) == 5
    for r in results:
        assert r.trend_direction == "increasing"
        assert r.trend_slope is not None
        assert r.trend_slope > 0.05
        assert r.is_waste_flagged


def test_waste_detection_stable():
    """5 windows with constant EPU ~2.0"""
    windows = []
    base_time = datetime(2026, 1, 1)
    for i in range(5):
        windows.append(
            {
                "start_time": base_time + timedelta(days=i * 7),
                "end_time": base_time + timedelta(days=(i + 1) * 7),
                "total_energy_kwh": 200.0,
                "total_units_produced": 100,
            }
        )
    results = detect_energy_waste("machine-01", _windows=windows)
    
    assert len(results) == 5
    for r in results:
        assert r.trend_direction == "stable"
        assert r.trend_slope is not None
        assert abs(r.trend_slope) < 0.05
        assert not r.is_waste_flagged


def test_waste_detection_proportional():
    """energy increases but output increases proportionally -> is_waste_flagged=False"""
    windows = []
    base_time = datetime(2026, 1, 1)
    for i in range(5):
        windows.append(
            {
                "start_time": base_time + timedelta(days=i * 7),
                "end_time": base_time + timedelta(days=(i + 1) * 7),
                "total_energy_kwh": 200.0 + (i * 100.0),
                "total_units_produced": 100 + (i * 50),
            }
        )
    results = detect_energy_waste("machine-01", _windows=windows)
    
    assert len(results) == 5
    for r in results:
        assert r.trend_direction == "stable"
        assert r.trend_slope is not None
        assert abs(r.trend_slope) < 0.05
        assert not r.is_waste_flagged


def test_config_loading():
    """verify config loads correctly"""
    config = _load_energy_config("test-machine")
    assert "tag_mappings" in config
    assert "waste_detection" in config
    assert config["tag_mappings"]["energy_consumption"] == "energy_consumption"
    assert config["waste_detection"]["slope_threshold"] == 0.05
