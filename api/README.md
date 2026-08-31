# Smart Manufacturing Intelligence API

This API layer is built with FastAPI to expose the Phase 3 analytics functions.

## Endpoints
- `GET /health`: Basic connectivity check
- `GET /oee`: OEE computation
- `GET /quality-prediction`: Real-time batch quality forecasting
- `GET /anomalies`: Anomaly detections
- `GET /bottleneck`: Constraints analysis
- `GET /energy`: Energy profiling

OpenAPI specification is automatically generated and accessible at `/docs` when running the application.

## Development

Set up via `uv` or standard Python `venv`:

```bash
uv venv
uv sync
```

To run integration tests:
```bash
# Ensure you seed the db first
python seed_db.py
pytest test_integration.py
```
