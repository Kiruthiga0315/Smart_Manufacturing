# Model Card: Quality Prediction

## Model Details
- **Architecture**: LightGBM binary classifier
- **Version**: `0.1.0-synthetic`

## Intended Use
- **Purpose**: Flag probable defects before final inspection to optimize quality control and reduce scrap.

## Training Data
- **Source**: ⚠️ **SYNTHETIC DATA**
- **Description**: The training data is generated synthetically to simulate a manufacturing environment.
- **Correlations Injected**:
  - Base defect rate is ~8% (base logit -2.5).
  - Temperature outside [170, 210]°C: +0.25 logit per degree of deviation.
  - Vibration > 2.5 mm/s: +2.0 logit per unit of excess vibration.
  - Pressure outside [7, 13] bar: +0.8 logit per unit of deviation.
  - Machine `machine-03` has inherently higher defect rate: +1.5 logit.

## Evaluation Data
- **Split**: Time-based test split (last 20% of the chronologically sorted synthetic dataset).

## Metrics
- **Precision**: Reported at training time (typically >= 0.70)
- **Recall**: Reported at training time (typically >= 0.60)
- **F1 Score**: Reported at training time (typically >= 0.65)
- **Confusion Matrix**: Reported at training time.

## Limitations
- **Synthetic Data**: The model is trained purely on synthetic data and does not capture real process noise, tooling wear, or material variability.

## Ethical Considerations
- **Human in the Loop**: The model should augment quality engineer judgment, not replace it. Predictions serve as early warnings, not final decisions.

## Retraining
- **Schedule**: Weekly recommended, or upon significant process changes.
- **Data Requirement**: A minimum of 500 real labeled samples should be collected before production use.
