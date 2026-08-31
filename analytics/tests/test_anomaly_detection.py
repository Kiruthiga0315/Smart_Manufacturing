from __future__ import annotations

import pytest
import numpy as np
import pandas as pd
from datetime import datetime
from analytics.anomaly_detection import (
    evaluate_on_synthetic,
    train_anomaly_detector,
    detect_anomalies,
    _load_anomaly_config
)
from analytics.models import AnomalyEvent

def test_evaluate_on_synthetic():
    metrics = evaluate_on_synthetic()
    assert metrics.detection_rate >= 0.80
    assert metrics.false_positive_rate <= 0.10

def test_train_and_detect():
    np.random.seed(42)
    df_train = pd.DataFrame({
        "temperature": np.random.normal(190, 10, 1000),
        "pressure": np.random.normal(10, 1, 1000)
    })
    
    model = train_anomaly_detector("mach1", ["temperature", "pressure"], training_data=df_train)
    
    df_test = pd.DataFrame({
        "temperature": [190.0, 300.0],
        "pressure": [10.0, 1.0]
    })
    
    events = detect_anomalies("mach1", df_test, model, threshold=0.0)
    assert len(events) > 0
    assert all(isinstance(e, AnomalyEvent) for e in events)

def test_config_loading():
    config = _load_anomaly_config("non_existent_machine")
    assert "contamination" in config
    assert "n_estimators" in config
    assert "score_threshold" in config

def test_anomaly_event_model():
    event = AnomalyEvent(
        machine_id="m1",
        tag_id="t1",
        timestamp=datetime.now(),
        anomaly_score=-0.5,
        raw_value=100.0
    )
    assert event.is_anomaly is True
