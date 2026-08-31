from __future__ import annotations

import os
import yaml
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Optional
from sklearn.ensemble import IsolationForest

from analytics.models import AnomalyEvent, AnomalyEvaluationMetrics

def _load_anomaly_config(machine_id: str) -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "config", "anomaly_thresholds.yaml")
    defaults = {"contamination": 0.01, "n_estimators": 100, "score_threshold": -0.5}
    if not os.path.exists(config_path):
        return defaults

    with open(config_path, "r") as f:
        config = yaml.safe_load(f) or {}

    global_defaults = config.get("defaults", {})
    machine_overrides = config.get("overrides", {}).get(machine_id, {})

    merged = {**defaults, **global_defaults, **machine_overrides}
    # Normalise legacy key
    if "threshold" in merged and "score_threshold" not in merged:
        merged["score_threshold"] = merged.pop("threshold")
    return merged

def train_anomaly_detector(
    machine_id: str,
    tag_ids: list[str],
    training_data: Optional[pd.DataFrame] = None,
    db_engine = None
) -> IsolationForest:
    config = _load_anomaly_config(machine_id)
    contamination = config.get("contamination", 0.05)
    n_estimators = config.get("n_estimators", 100)

    if training_data is None:
        if db_engine is None:
            raise ValueError("Must provide training_data or db_engine")
        tags_str = ", ".join(f"'{t}'" for t in tag_ids)
        query = f"""
            SELECT tag_id, bucket as timestamp, avg_value as value
            FROM readings_1min_agg
            WHERE machine_id = '{machine_id}' AND tag_id IN ({tags_str})
            ORDER BY bucket DESC
            LIMIT 10000
        """
        df = pd.read_sql(query, db_engine)
        if df.empty:
            raise ValueError(f"No training data found for machine {machine_id}")
        df = df.pivot(index="timestamp", columns="tag_id", values="value").dropna()
    else:
        df = training_data.copy()

    features = df.select_dtypes(include=[np.number]) if not df.empty else df
    model = IsolationForest(contamination=contamination, n_estimators=n_estimators, random_state=42)
    model.fit(features)
    return model

def detect_anomalies(
    machine_id: str,
    readings: pd.DataFrame,
    model: IsolationForest,
    threshold: Optional[float] = None
) -> list[AnomalyEvent]:
    config = _load_anomaly_config(machine_id)
    if threshold is None:
        threshold = config.get("score_threshold", -0.5)
    
    df = readings.copy()
    features = df.select_dtypes(include=[np.number]) if not df.empty else df
        
    scores = model.decision_function(features)
    events = []
    
    if "tag_id" in df.columns and "timestamp" in df.columns and "value" in df.columns:
        for i, row in df.iterrows():
            score = scores[i]
            if score < threshold:
                events.append(AnomalyEvent(
                    machine_id=machine_id,
                    tag_id=row["tag_id"],
                    timestamp=row["timestamp"],
                    anomaly_score=float(score),
                    raw_value=float(row["value"])
                ))
    else:
        for i, (idx, row) in enumerate(df.iterrows()):
            score = scores[i]
            if score < threshold:
                timestamp = idx if df.index.name == "timestamp" else (row.get("timestamp") or pd.Timestamp.now())
                for col in features.columns:
                    events.append(AnomalyEvent(
                        machine_id=machine_id,
                        tag_id=str(col),
                        timestamp=timestamp,
                        anomaly_score=float(score),
                        raw_value=float(row[col])
                    ))
    return events

def write_anomaly_events(events: list[AnomalyEvent], db_engine = None) -> int:
    if not events or db_engine is None:
        return 0
    records = [{
        "machine_id": e.machine_id,
        "tag_id": e.tag_id,
        "timestamp_utc": e.timestamp,
        "anomaly_score": e.anomaly_score,
        "raw_value": e.raw_value
    } for e in events]
    
    df = pd.DataFrame(records)
    df.to_sql("anomaly_events", db_engine, if_exists="append", index=False)
    return len(events)

def evaluate_on_synthetic(
    n_normal: int = 5000,
    n_anomalous: int = 100,
    seed: int = 42,
    *,
    machine_id: str = "synthetic-eval",
    threshold: Optional[float] = None,
) -> AnomalyEvaluationMetrics:
    """Evaluate anomaly detection on synthetic data.

    Uses the **production** score_threshold from config by default so that
    reported metrics reflect what the detector would actually flag in
    production.  Pass ``threshold`` explicitly to override.
    """
    config = _load_anomaly_config(machine_id)
    if threshold is None:
        threshold = config.get("score_threshold", -0.1)

    np.random.seed(seed)
    
    temp = np.random.normal(190, 10, n_normal)
    pres = np.random.normal(10, 1, n_normal)
    vibr = np.random.normal(1.5, 0.5, n_normal)
    X_normal = pd.DataFrame({"temperature": temp, "pressure": pres, "vibration": vibr})
    
    temp_anom = np.random.normal(190 + 5*10, 10, n_anomalous)
    pres_anom = np.random.normal(10 - 4*1, 1, n_anomalous)
    vibr_anom = np.random.normal(1.5 + 6*0.5, 0.5, n_anomalous)
    X_anomalous = pd.DataFrame({"temperature": temp_anom, "pressure": pres_anom, "vibration": vibr_anom})
    
    model = IsolationForest(contamination=0.01, random_state=seed)
    model.fit(X_normal)
    
    scores_normal = model.decision_function(X_normal)
    scores_anomalous = model.decision_function(X_anomalous)
    
    fp = np.sum(scores_normal < threshold)
    tp = np.sum(scores_anomalous < threshold)
    
    fpr = float(fp / n_normal)
    tpr = float(tp / n_anomalous)
    
    return AnomalyEvaluationMetrics(
        detection_rate=tpr,
        false_positive_rate=fpr,
        total_normal=n_normal,
        total_anomalous=n_anomalous,
        detected_anomalies=int(tp),
        false_positives=int(fp)
    )
