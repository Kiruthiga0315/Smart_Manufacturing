from __future__ import annotations

import pytest
import numpy as np
import pandas as pd
import lightgbm as lgb
from analytics.quality_prediction import generate_synthetic_dataset, train_model, predict

def test_synthetic_dataset_shape():
    df = generate_synthetic_dataset(n_samples=50000)
    assert len(df) == 50000
    
    expected_cols = {"timestamp", "machine_id", "temperature", "pressure", "cycle_time", "vibration", "defect"}
    assert set(df.columns) == expected_cols
    
    defect_rate = df["defect"].mean()
    assert 0.05 <= defect_rate <= 0.40

def test_time_based_split():
    df = generate_synthetic_dataset(n_samples=1000)
    df = df.sort_values("timestamp").reset_index(drop=True)
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]
    
    assert test_df["timestamp"].min() >= train_df["timestamp"].max()

def test_model_training_metrics():
    model, metrics = train_model()
    
    assert metrics.precision >= 0.70
    assert metrics.recall >= 0.60
    assert metrics.f1 >= 0.65

def test_predict_returns_valid_output():
    model, _ = train_model()
    
    process_params = {
        "temperature": 190.0,
        "pressure": 10.0,
        "cycle_time": 35.0,
        "vibration": 1.5,
        "machine_id": "machine-01"
    }
    
    prediction = predict(model, process_params)
    
    assert 0.0 <= prediction.defect_probability <= 1.0
    assert len(prediction.top_features) > 0
    assert len(prediction.top_features) <= 5

def test_high_risk_prediction():
    model, _ = train_model()
    
    normal_params = {
        "temperature": 190.0,
        "pressure": 10.0,
        "cycle_time": 35.0,
        "vibration": 1.5,
        "machine_id": "machine-01"
    }
    
    extreme_params = {
        "temperature": 240.0,
        "pressure": 10.0,
        "cycle_time": 35.0,
        "vibration": 5.0,
        "machine_id": "machine-01"
    }
    
    normal_pred = predict(model, normal_params)
    extreme_pred = predict(model, extreme_params)
    
    assert extreme_pred.defect_probability > normal_pred.defect_probability
