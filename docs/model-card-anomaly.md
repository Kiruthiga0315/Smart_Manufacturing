# Model Card: Anomaly Detection

## Model Details
- **Model Type**: Isolation Forest (scikit-learn)
- **Architecture**: Per-machine instance trained dynamically on recent historical data

## Intended Use
- **Primary Use Case**: Real-time anomaly detection on sensor readings (e.g. temperature, pressure, vibration).
- **Users**: Plant operators, maintenance engineers, and data science team for monitoring equipment health.

## Training Data
- **Source**: `readings_1min_agg` hypertable in TimescaleDB.
- **Window**: Rolling window of 'normal' recent historical readings.

## Model Configuration & Thresholds
- **Threshold**: Configurable per machine via YAML (`analytics/config/anomaly_thresholds.yaml`). **Note: Current default threshold (-0.1) was tuned/validated only on synthetic data — MUST RE-VALIDATE once real historical data exists.**
- **Hyperparameters**: Configurable `contamination` and `n_estimators`.

## Performance Metrics
Evaluated on synthetic test cases representing typical sensor distributions:
- **Detection Rate (Recall)**: Assessed to ensure anomalies are caught (>80% target).
- **False Positive Rate**: Minimized to reduce alert fatigue (<10% target).

## Limitations
- **Cold Start Problem**: Needs a minimum window of training data before the model can be accurately initialized.
- **Slow Drift**: May miss slow, gradual drift as anomalous since the model adapts to recent data if not explicitly handled.
- **Unsupervised**: Since the training data lacks labeled anomalies, performance metrics depend heavily on synthetic evaluation or domain expert feedback.

## Outputs and Retraining
- **Output**: Writes anomalous readings as events to the `anomaly_events` hypertable.
- **Retraining Strategy**: Recommended daily retraining on a rolling window.
