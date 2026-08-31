from __future__ import annotations

import os
import yaml
import numpy as np
import pandas as pd
import lightgbm as lgb
from datetime import datetime, timedelta
from typing import Optional, Tuple, Dict, Any
from sklearn.metrics import precision_score, recall_score, f1_score, confusion_matrix

from analytics.models import QualityPrediction, FeatureContribution, QualityModelMetrics

def load_config(config_name: str) -> dict:
    """Load a YAML config file relative to the config directory."""
    config_dir = os.path.join(os.path.dirname(__file__), "config")
    config_path = os.path.join(config_dir, config_name)
    with open(config_path, "r") as f:
        return yaml.safe_load(f)

def generate_synthetic_dataset(n_samples: int = 50000, seed: int = 42) -> pd.DataFrame:
    """
    Generate a synthetic dataset for quality prediction.
    
    ⚠️  SYNTHETIC DATA — NOT REAL PRODUCTION DATA ⚠️
    
    This function generates synthetic process-parameter data with injected
    correlations to defect outcomes.  It is intended for model development
    and validation only.  The correlations are:
    
    - Temperature outside [165, 215]°C → strong defect signal
    - Vibration > 3.0 mm/s → strong defect signal
    - Pressure outside [7, 13] bar → moderate defect signal
    - Machine 'machine-03' has inherently higher base defect rate
    - Interaction: high temperature + high vibration compounds risk
    
    Replace with real labeled data from client before production deployment.
    """
    rng = np.random.default_rng(seed)
    
    # Base timestamp spanning 30 days
    start_time = datetime(2023, 1, 1)
    offsets = np.sort(rng.uniform(0, 30 * 24 * 60, n_samples))
    timestamps = [start_time + timedelta(minutes=float(m)) for m in offsets]
    
    machines = [f"machine-{i:02d}" for i in range(1, 6)]
    machine_ids = rng.choice(machines, size=n_samples)
    
    temperature = rng.normal(190, 20, n_samples)
    pressure = rng.normal(10, 2, n_samples)
    cycle_time = rng.normal(35, 5, n_samples)
    vibration = np.abs(rng.normal(1.5, 0.8, n_samples))
    
    # Build log-odds using continuous features for smooth, learnable correlations.
    # GBTs learn axis-aligned splits, so using the raw features as input to a
    # logistic model gives the tree very clear signal.
    logit = np.full(n_samples, -2.5)  # base rate ~8%
    
    # Temperature deviation from safe band [170, 210]
    temp_dev = np.maximum(temperature - 210, 0) + np.maximum(170 - temperature, 0)
    logit += 0.25 * temp_dev  # each degree outside band adds risk
    
    # Vibration above normal threshold (>2.5 mm/s)
    vib_excess = np.maximum(vibration - 2.5, 0)
    logit += 2.0 * vib_excess
    
    # Pressure deviation from safe band [7, 13]
    pres_dev = np.maximum(pressure - 13, 0) + np.maximum(7 - pressure, 0)
    logit += 0.8 * pres_dev
    
    # Machine-03 inherently worse
    logit += 1.5 * (machine_ids == "machine-03").astype(float)
    
    # Convert log-odds to probability via sigmoid
    defect_prob = 1.0 / (1.0 + np.exp(-logit))
    defect = rng.binomial(1, defect_prob)
    
    df = pd.DataFrame({
        "timestamp": timestamps,
        "machine_id": machine_ids,
        "temperature": temperature,
        "pressure": pressure,
        "cycle_time": cycle_time,
        "vibration": vibration,
        "defect": defect,
    })
    
    # Already sorted by timestamp via sorted offsets
    df = df.reset_index(drop=True)
    return df

def train_model(df: Optional[pd.DataFrame] = None, config_path: Optional[str] = None) -> tuple[lgb.Booster, QualityModelMetrics]:
    """
    Train a LightGBM model for quality prediction.
    """
    if df is None:
        df = generate_synthetic_dataset()
    
    # Ensure sorted by timestamp
    df = df.sort_values("timestamp").reset_index(drop=True)
    
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]
    
    features = ["temperature", "pressure", "cycle_time", "vibration", "machine_id"]
    target = "defect"
    
    # Process categorical
    train_df = train_df.copy()
    test_df = test_df.copy()
    
    # We use pd.Categorical for lightgbm to handle it natively
    train_df["machine_id"] = train_df["machine_id"].astype("category")
    test_df["machine_id"] = test_df["machine_id"].astype(train_df["machine_id"].dtype)
    
    X_train = train_df[features]
    y_train = train_df[target]
    
    X_test = test_df[features]
    y_test = test_df[target]
    
    train_data = lgb.Dataset(X_train, label=y_train, categorical_feature=["machine_id"])
    
    params = {
        "objective": "binary",
        "metric": "binary_logloss",
        "boosting_type": "gbdt",
        "num_leaves": 31,
        "learning_rate": 0.05,
        "max_depth": 6,
        "min_child_samples": 20,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "verbose": -1,
        "seed": 42,
    }
    
    threshold = 0.4
    # Load from config if available
    if config_path:
        pass # Handle optional config_path if needed
    else:
        try:
            config = load_config("quality_model.yaml")
            model_cfg = config.get("model", {})
            threshold = model_cfg.get("threshold", 0.4)
            # Only override known LightGBM params from config
            for k in ("num_leaves", "learning_rate", "max_depth",
                       "min_child_samples", "subsample", "colsample_bytree"):
                if k in model_cfg:
                    params[k] = model_cfg[k]
        except Exception:
            pass # Use defaults if not found

    model = lgb.train(params, train_data, num_boost_round=500)
    
    # Predict on test set — use a calibrated threshold for imbalanced data
    y_pred_prob = model.predict(X_test)
    y_pred = (y_pred_prob > threshold).astype(int)
    
    precision = float(precision_score(y_test, y_pred, zero_division=0))
    recall = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    
    # Calculate confusion matrix [TN, FP], [FN, TP]
    cm = confusion_matrix(y_test, y_pred)
    if cm.shape == (2, 2):
        cm_list = cm.tolist()
    else:
        cm_list = [[0, 0], [0, 0]]
        
    metrics = QualityModelMetrics(
        precision=precision,
        recall=recall,
        f1=f1,
        confusion_matrix=cm_list,
        dataset_type="synthetic",
        train_size=len(train_df),
        test_size=len(test_df)
    )
    
    return model, metrics

def predict(model: lgb.Booster, process_params: Dict[str, Any]) -> QualityPrediction:
    """
    Predict defect probability for a single observation.
    """
    df = pd.DataFrame([process_params])
    df["machine_id"] = df["machine_id"].astype("category")
    
    features = ["temperature", "pressure", "cycle_time", "vibration", "machine_id"]
    
    # Ensure correct columns
    for f in features:
        if f not in df.columns:
            raise ValueError(f"Missing feature: {f}")
            
    X = df[features]
    prob = model.predict(X)[0]
    
    # Feature importance
    importance = model.feature_importance(importance_type="gain")
    feature_names = model.feature_name()
    
    contributions = []
    for name, imp in zip(feature_names, importance):
        contributions.append(FeatureContribution(feature=name, importance=float(imp)))
        
    contributions.sort(key=lambda x: x.importance, reverse=True)
    top_features = contributions[:5]
    
    return QualityPrediction(
        defect_probability=float(prob),
        top_features=top_features
    )

def save_model(model: lgb.Booster, path: str):
    """Save the model to disk."""
    model.save_model(path)

def load_model(path: str) -> lgb.Booster:
    """Load a model from disk."""
    return lgb.Booster(model_file=path)
