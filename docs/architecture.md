# Architecture

## 1. System Context
The Smart Manufacturing Intelligence (SMI) platform collects high-frequency telemetry from factory floor equipment, stores it efficiently for time-series analysis, enriches it with production context from the plant MES, applies machine learning models (quality prediction, anomaly detection), and serves insights to operators via a real-time dashboard.

## 2. Container Diagram

```mermaid
graph TD
    %% Shop Floor / Device Layer
    subgraph ShopFloor[Shop Floor]
        PLC[PLCs / Sensors]
    end

    %% Connectivity Layer
    subgraph ConnectivityLayer[Connectivity Layer]
        OPC[OPC UA Client]
        Modbus[Modbus TCP Client]
        MQTT[MQTT Client]
        Redis[Redis Pub/Sub Queue]
    end

    %% Historian Layer
    subgraph HistorianLayer[Historian Layer]
        Ingestion[Ingestion Service]
        Timescale[(TimescaleDB<br/>smi_db)]
        ContextJoin[Context Join Service]
    end

    %% MES Integration Branch
    subgraph MESLayer[MES Integration Layer]
        MES_Connector[MES Connector]
        MES_System[(Plant MES)]
    end

    %% Analytics Layer
    subgraph AnalyticsLayer[Analytics Layer]
        OEE[OEE Engine]
        Quality[Quality ML Model<br/>LightGBM]
        Anomaly[Anomaly ML Model<br/>Isolation Forest]
        Bottleneck[Bottleneck Engine]
        Energy[Energy Analytics]
    end

    %% API Layer
    subgraph APILayer[API Layer]
        FastAPI[FastAPI Server]
    end

    %% Presentation Layer
    subgraph PresentationLayer[Presentation Layer]
        Dashboard[React Dashboard]
    end

    %% Data Flow Connections
    PLC -- "OPC UA (Binary/Cert-Auth)" --> OPC
    PLC -- "Modbus TCP" --> Modbus
    PLC -- "MQTT (JSON/TLS)" --> MQTT

    OPC -- "JSON over Redis Pub/Sub" --> Redis
    Modbus -- "JSON over Redis Pub/Sub" --> Redis
    MQTT -- "JSON over Redis Pub/Sub" --> Redis

    Redis -- "JSON over Redis Pub/Sub" --> Ingestion
    Ingestion -- "SQL INSERT (raw_readings)" --> Timescale
    
    MES_System -- "REST / HTTP (JSON)" --> MES_Connector
    MES_Connector -- "SQL INSERT (batches, shifts, products)" --> Timescale
    
    ContextJoin -- "SQL SELECT" --> Timescale
    ContextJoin -- "SQL INSERT (reading_context)" --> Timescale

    %% Analytics reading from Historian
    OEE -- "SQL SELECT (readings_1min_agg, raw_readings)" --> Timescale
    Quality -- "SQL SELECT (raw_readings)" --> Timescale
    Anomaly -- "SQL SELECT (readings_1min_agg)" --> Timescale
    Bottleneck -- "SQL SELECT" --> Timescale
    Energy -- "SQL SELECT (power, part_count)" --> Timescale
    
    %% Anomaly writing back
    Anomaly -- "SQL INSERT (anomaly_events)" --> Timescale

    %% API to Analytics
    FastAPI -- "Python Method Calls" --> OEE
    FastAPI -- "Python Method Calls" --> Quality
    FastAPI -- "Python Method Calls" --> Anomaly
    FastAPI -- "Python Method Calls" --> Bottleneck
    FastAPI -- "Python Method Calls" --> Energy

    %% Dashboard to API
    Dashboard -- "REST / HTTP (JSON, API Key Auth)" --> FastAPI
```

## 3. Component Diagram

### 3.1 Connectivity Layer
Responsible for edge connectivity. Polling/subscribing to OT protocols (OPC UA, Modbus TCP, MQTT) and publishing a unified JSON payload to a Redis Pub/Sub topic to decouple ingestion from DB latency.

### 3.2 Historian Layer
Reads from Redis and bulk-inserts into TimescaleDB `raw_readings` hypertable. Contains a `Context Join Service` that continuously links raw readings to active shifts and batches in the background.

### 3.3 Analytics Layer
Python library computing real-time OEE, tracking energy-per-unit, detecting bottlenecks via cycle times, isolating anomalies (Isolation Forest), and predicting quality defects (LightGBM).

### 3.4 API Layer
FastAPI application exposing the analytics capabilities via REST endpoints, secured with API key authentication (to be upgraded to OAuth2/OIDC).

### 3.5 Presentation Layer
React-based dashboard providing views into OEE, Anomalies, Quality, Energy, and Bottlenecks.

## 4. Deployment Diagram
Refer to `/docs/deployment-guide.md` for production deployment instructions.

## 5. Technology Stack Decisions
- **TimescaleDB**: Chosen over plain PostgreSQL for native time-series partitioning (hypertables) and continuous aggregates, essential for high-frequency telemetry.
- **Redis**: Acts as an ephemeral buffer to protect the DB from ingestion spikes.
- **FastAPI**: Provides async support and automatic OpenAPI documentation.
- **LightGBM**: Chosen for quality prediction due to its native handling of categorical features and performance on tabular process data.
