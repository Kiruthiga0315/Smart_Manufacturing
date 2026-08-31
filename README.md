# Smart Manufacturing Intelligence

An industrial IoT and ML analytics platform designed for real-time manufacturing telemetry ingestion, persistent storage via a historian, machine learning-driven analytics (OEE, quality prediction, anomaly detection), and BI-style visualization.

## Architecture Overview

The system is composed of 4 key layers:

1. **Connectivity**: Python-based edge services connecting to PLCs and factory equipment using industrial protocols (OPC UA, Modbus) and standard IoT protocols (MQTT).
2. **Historian**: A robust data storage layer using TimescaleDB (PostgreSQL) for high-frequency time-series telemetry combined with relational metadata.
3. **Analytics**: The ML and compute engine responsible for calculating OEE, predicting quality metrics, and detecting anomalies and bottlenecks.
4. **Presentation**: A FastAPI backend serving computed metrics and predictions, consumed by a React dashboard or Grafana for visualization.

## Architecture Diagram

*(Placeholder for Architecture Diagram - to be added later)*

## Local Development Setup

### Prerequisites
- Docker and Docker Compose
- Python 3.11+
- `uv` (Python dependency manager)
- Node.js 18+ (if working on the dashboard)

### Steps

1. **Environment Variables**:
   Copy the example environment file and fill in your local values.
   ```bash
   cp .env.example .env
   ```

2. **Start Infrastructure**:
   Launch the local databases and brokers using Docker Compose.
   ```bash
   cd infra
   docker-compose up -d
   ```

3. **Install Dependencies**:
   We use `uv` for Python dependency management. Navigate to the Python service directories (`connectivity`, `historian`, `analytics`, `api`) and install dependencies.
   ```bash
   # Example for API
   cd api
   uv venv
   source .venv/bin/activate
   uv pip install -r pyproject.toml
   ```

4. **Run Services**:
   Run the individual services (API, ingestion scripts, etc.) locally as needed for development.
