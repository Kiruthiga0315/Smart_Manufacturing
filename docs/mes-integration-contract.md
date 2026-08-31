# MES Integration Contract

This document outlines the API contract for pushing computed analytics from the Smart Manufacturing Intelligence platform to the external Manufacturing Execution System (MES).

## Communication Pattern
- **Direction**: Platform -> MES (Push)
- **Protocol**: HTTP(S) REST
- **Data Format**: JSON (`application/json`)
- **Authentication**: Configurable (API Key passed in `Authorization` header by default; optionally OAuth2 Client Credentials flow).
- **Trigger**: Scheduled (e.g., end of shift/batch) or Event-Driven (e.g., immediately on anomaly detection).
- **Idempotency**: All push payloads include an `idempotency_key` (UUID/Hash) to prevent duplicate records on the MES during retry attempts.

## Expected Acknowledgment (Ack)
The MES should respond with:
- **200/201** for success.
- **4xx/5xx** for failure.
  
Success payload example:
```json
{
  "status": "success",
  "received_idempotency_key": "abc-123",
  "mes_record_id": "mes-9991"
}
```

## Failure Handling & Retries
If the MES push fails (timeout, 5xx, auth failure):
- Local analytics/dashboard state remains completely unaffected.
- The failed push is queued for a background retry with exponential backoff.
- The system surfaces a "MES sync degraded" status flag in local health checks.

## Data Payloads

### 1. OEE Push
Pushed periodically or at end of shift/batch.

**Handling `has_data=false`**: 
If `has_data=false` (e.g., machine was disconnected, no telemetry received), the connector MUST either skip pushing entirely OR push with `status: "no_data"` to explicitly indicate a lack of data. It must **never** push `oee: 0.0` as a legitimate measurement if data is missing, preventing the MES from recording a false 0%.

**Example Payload**:
```json
{
  "idempotency_key": "uuid-v4-here",
  "type": "oee",
  "machine_id": "machine-001",
  "start_time": "2026-08-01T00:00:00Z",
  "end_time": "2026-08-02T00:00:00Z",
  "oee": 0.85,
  "availability": 0.90,
  "performance": 0.95,
  "quality": 0.99,
  "has_data": true,
  "status": "valid" // or "no_data" if has_data=false
}
```

### 2. Quality Prediction Push
Pushed per batch or unit.

**Example Payload**:
```json
{
  "idempotency_key": "uuid-v4-here",
  "type": "quality",
  "machine_id": "machine-001",
  "batch_id": "batch-100",
  "defect_probability": 0.15,
  "top_features": [
    {"feature": "temperature", "importance": 0.08}
  ],
  "has_data": true,
  "status": "valid"
}
```

### 3. Anomaly Alert Push
Pushed immediately upon detection.

**Example Payload**:
```json
{
  "idempotency_key": "uuid-v4-here",
  "type": "anomaly",
  "machine_id": "machine-001",
  "tag_id": "temperature",
  "timestamp": "2026-08-01T10:05:00Z",
  "anomaly_score": 0.95,
  "raw_value": 150.5
}
```
