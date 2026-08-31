"""Smart Manufacturing Intelligence — Analytics Layer.

Provides OEE computation, quality prediction, anomaly detection,
bottleneck identification, and energy analytics.  Every public function
accepts explicit parameters and returns structured Pydantic models.

Usage from the API layer::

    from analytics.oee import compute_oee, compute_oee_by_shift, compute_oee_by_line
    from analytics.quality_prediction import predict, train_model
    from analytics.anomaly_detection import detect_anomalies, train_anomaly_detector
    from analytics.bottleneck import detect_bottleneck
    from analytics.energy import compute_energy_per_unit, detect_energy_waste
"""

__version__ = "0.1.0"
