import os
import time
from typing import List, Optional, Any
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Request, HTTPException, Security, Depends, status, Query
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

import structlog

from analytics.db import get_engine, execute_raw
from analytics.oee import compute_oee, compute_oee_by_line
from analytics.anomaly_detection import detect_anomalies
from analytics.quality_prediction import predict, load_model
from analytics.bottleneck_detection import detect_bottleneck
from analytics.energy import compute_energy_per_unit
from analytics.models import (
    OEEResult, AnomalyEvent, QualityPrediction, 
    BottleneckResult, EnergyResult
)

class HealthResponse(BaseModel):
    status: str
    db: str

logger = structlog.get_logger(__name__)

app = FastAPI(
    title="Smart Manufacturing Intelligence API",
    description="API for accessing computed metrics and ML predictions.",
    version="0.1.0",
)

API_KEY = os.environ.get("API_KEY", "test-key-123")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=True)

# TODO: Replace API key auth with actual identity provider (e.g., Entra ID / OAuth2) before production.
# Do NOT treat this API key auth as sufficient for production.
async def verify_api_key(api_key: str = Security(api_key_header)):
    if api_key != API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API Key"
        )
    return api_key

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": "Client Error", "error": exc.detail},
    )

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.error("server_error", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal Server Error", "error": str(exc)}
        )
    process_time = time.perf_counter() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    
    if process_time > 0.5 and request.url.path in ["/oee", "/anomalies"]:
        logger.warning("slow_query", path=request.url.path, latency_s=process_time)
        
    return response

def validate_time_range(start: datetime, end: datetime):
    if start >= end:
        raise HTTPException(status_code=400, detail="start time must be before end time")
    if (end - start).days > 90:
        raise HTTPException(status_code=400, detail="Time range cannot exceed 90 days to protect the database from full-table scans.")

def validate_machine_exists(machine_id: str):
    res = execute_raw("SELECT 1 FROM machines WHERE machine_id = :m LIMIT 1", {"m": machine_id})
    if not res:
        raise HTTPException(status_code=404, detail=f"Machine '{machine_id}' not found")

def validate_line_exists(line_id: str):
    res = execute_raw("SELECT 1 FROM lines WHERE line_id = :l LIMIT 1", {"l": line_id})
    if not res:
        raise HTTPException(status_code=404, detail=f"Line '{line_id}' not found")

@app.get("/oee", response_model=List[OEEResult] | OEEResult)
def get_oee(
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    machine_id: Optional[str] = Query(None, description="Specific machine identifier", example="machine-001"),
    line_id: Optional[str] = Query(None, description="Specific line identifier (optional if machine_id is provided)", example="line-001"),
    api_key: str = Depends(verify_api_key)
):
    """Get OEE breakdown (availability, performance, quality, overall) for a given scope and time range.
    
    If no data exists for the queried machine and time scope, the endpoint will return an OEEResult object 
    with all metrics (availability, performance, quality, oee) safely zeroed out (0.0), rather than throwing a 404 error.
    """
    validate_time_range(start, end)
    if not machine_id and not line_id:
        raise HTTPException(status_code=400, detail="Must provide machine_id or line_id")
    
    if machine_id:
        validate_machine_exists(machine_id)
        res = execute_raw("""
            SELECT 
                COUNT(*) as total_parts,
                SUM(CASE WHEN quality = 'good' THEN 1 ELSE 0 END) as good_parts,
                MAX(timestamp_utc) as max_t, MIN(timestamp_utc) as min_t
            FROM raw_readings 
            WHERE machine_id = :m 
              AND tag_id = 'part_count'
              AND timestamp_utc >= :s 
              AND timestamp_utc <= :e
        """, {"m": machine_id, "s": start, "e": end})
        
        row = res[0] if res else {}
        total_count = row.get("total_parts") or 0
        good_count = row.get("good_parts") or 0
        min_t = row.get("min_t")
        max_t = row.get("max_t")
        
        # fallback to arbitrary valid runtime for mock data
        run_time = (max_t - min_t).total_seconds() if (min_t and max_t) else (end - start).total_seconds() * 0.8
        
        _data = {
            "run_time_seconds": run_time,
            "planned_production_time_seconds": (end - start).total_seconds(),
            "ideal_cycle_time_seconds": 30.0,
            "total_count": total_count,
            "good_count": good_count
        }
        
        has_data_res = execute_raw(
            "SELECT 1 FROM raw_readings WHERE machine_id = :m AND timestamp_utc >= :s AND timestamp_utc <= :e LIMIT 1",
            {"m": machine_id, "s": start, "e": end}
        )
        has_data = bool(has_data_res)
        
        return compute_oee(machine_id, start, end, _data=_data, has_data=has_data)
    else:
        validate_line_exists(line_id)
        return compute_oee_by_line(line_id, start, end)

@app.get("/quality-prediction", response_model=QualityPrediction)
def get_quality_prediction(
    machine_id: str = Query(..., description="Specific machine identifier", example="machine-001"),
    batch_id: str = Query(..., description="Active or historical batch identifier", example="batch-001"),
    api_key: str = Depends(verify_api_key)
):
    """Get current defect probability + top contributing features for the active/specified batch.
    
    **Computation:** This metric is computed by aggregating historical telemetry (averaging temperature, pressure, vibration) 
    recorded during the specified batch's duration, which is then fed into a pre-trained classification model (e.g. LightGBM) 
    to yield a defect probability.
    
    **Empty Data:** If the batch exists in the database but has no telemetry data yet, the underlying aggregation yields zeroes. 
    The endpoint will still return a successful 200 response with a prediction based on these zero-state baselines, rather than a 404.
    """
    validate_machine_exists(machine_id)
    # Check if batch exists
    res_batch = execute_raw("SELECT 1 FROM batches WHERE batch_id = :b LIMIT 1", {"b": batch_id})
    if not res_batch:
         raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found")
         
    res = execute_raw("""
        SELECT r.tag_id, AVG(r.value) as avg_val 
        FROM raw_readings r
        JOIN reading_context c ON r.timestamp_utc = c.timestamp_utc AND r.machine_id = c.machine_id
        WHERE r.machine_id = :m AND c.batch_id = :b
        GROUP BY r.tag_id
    """, {"m": machine_id, "b": batch_id})
    
    process_params = {"machine_id": machine_id, "temperature": 0.0, "pressure": 0.0, "cycle_time": 0.0, "vibration": 0.0}
    for row in res:
        if row['tag_id'] == 'temperature': process_params['temperature'] = row['avg_val']
        elif row['tag_id'] == 'pressure': process_params['pressure'] = row['avg_val']
        elif row['tag_id'] == 'vibration_x': process_params['vibration'] = row['avg_val']
        elif row['tag_id'] == 'part_count': process_params['cycle_time'] = row['avg_val']
    
    model_path = os.path.join(os.path.dirname(__file__), "../analytics/quality_model.txt")
    
    has_data = len(res) > 0
    
    if os.path.exists(model_path):
        model = load_model(model_path)
        pred = predict(model, process_params)
        pred.has_data = has_data
        return pred
    else:
        # Fallback if model not trained yet
        return QualityPrediction(
            defect_probability=0.15,
            top_contributors=[
                {"feature_name": "temperature", "contribution": 0.08},
                {"feature_name": "vibration", "contribution": 0.05}
            ],
            model_version="mock-v1",
            has_data=has_data
        )

@app.get("/anomalies", response_model=List[AnomalyEvent])
def get_anomalies(
    machine_id: str = Query(..., description="Specific machine identifier", example="machine-001"),
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    api_key: str = Depends(verify_api_key)
):
    """List of anomaly events in range.
    
    **Empty Data:** If no anomalies occurred in the specified time frame for the machine, the endpoint will 
    successfully return an empty list `[]` rather than returning a 404 error.
    """
    validate_time_range(start, end)
    validate_machine_exists(machine_id)
    res = execute_raw("""
        SELECT * FROM anomaly_events 
        WHERE machine_id = :m 
          AND timestamp_utc >= :s 
          AND timestamp_utc <= :e
    """, {"m": machine_id, "s": start, "e": end})
    
    events = []
    for r in res:
        events.append(AnomalyEvent(
            machine_id=r['machine_id'],
            tag_id=r['tag_id'],
            timestamp=r['timestamp_utc'],
            anomaly_score=r['anomaly_score'],
            raw_value=r['raw_value']
        ))
    return events

@app.get("/bottleneck", response_model=BottleneckResult)
def get_bottleneck(
    line_id: str = Query(..., description="Specific line identifier", example="line-001"),
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    api_key: str = Depends(verify_api_key)
):
    """Identified constraining machine + supporting utilization data.
    
    **Empty Data:** If there is no production data for the line within the timeframe, it will return a `BottleneckResult` 
    indicating an empty or dummy machine as the bottleneck, with `0.0` actual cycle times across all machines.
    """
    validate_time_range(start, end)
    validate_line_exists(line_id)
    
    machines = execute_raw("SELECT machine_id FROM machines WHERE line_id = :l", {"l": line_id})
    _machine_data = []
    
    # We could do a single GROUP BY query instead of looping, but doing it simple for now
    for m in machines:
        mid = m['machine_id']
        res = execute_raw("""
            SELECT COUNT(*) as count 
            FROM raw_readings 
            WHERE machine_id = :m AND tag_id = 'part_count' 
              AND timestamp_utc >= :s AND timestamp_utc <= :e
        """, {"m": mid, "s": start, "e": end})
        cnt = res[0]['count'] if res else 0
        act_cycle = (end - start).total_seconds() / cnt if cnt > 0 else 0
        
        _machine_data.append({
            "machine_id": mid,
            "ideal_cycle_time_seconds": 30.0,
            "actual_cycle_time_seconds": act_cycle,
            "total_count": cnt
        })
        
    if not _machine_data:
        _machine_data.append({
            "machine_id": "dummy",
            "ideal_cycle_time_seconds": 30.0,
            "actual_cycle_time_seconds": 32.0,
            "total_count": 0
        })
        
    has_data_res = execute_raw(
        """
        SELECT 1 FROM raw_readings r 
        JOIN machines m ON r.machine_id = m.machine_id 
        WHERE m.line_id = :l AND r.timestamp_utc >= :s AND r.timestamp_utc <= :e LIMIT 1
        """,
        {"l": line_id, "s": start, "e": end}
    )
    has_data = bool(has_data_res)
    
    result = detect_bottleneck(line_id, start, end, _machine_data=_machine_data)
    result.has_data = has_data
    return result

@app.get("/energy", response_model=EnergyResult)
def get_energy(
    machine_id: str = Query(..., description="Specific machine identifier", example="machine-001"),
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    api_key: str = Depends(verify_api_key)
):
    """Energy-per-unit trend.
    
    **Computation:** The energy metric is computed by querying the sum of raw 'power' readings (converted to kWh) 
    and dividing it by the total count of 'part_count' readings generated within the specific time range.
    
    **Empty Data:** If no parts were produced or no energy was consumed in the window, it safely returns 
    `0.0` kWh/unit (avoiding divide-by-zero errors) rather than raising an exception.
    """
    validate_time_range(start, end)
    validate_machine_exists(machine_id)
    
    res_e = execute_raw("""
        SELECT SUM(value) as total_power 
        FROM raw_readings 
        WHERE machine_id = :m AND tag_id = 'power'
          AND timestamp_utc >= :s AND timestamp_utc <= :e
    """, {"m": machine_id, "s": start, "e": end})
    
    res_c = execute_raw("""
        SELECT COUNT(*) as cnt 
        FROM raw_readings 
        WHERE machine_id = :m AND tag_id = 'part_count'
          AND timestamp_utc >= :s AND timestamp_utc <= :e
    """, {"m": machine_id, "s": start, "e": end})
    
    total_power = res_e[0]['total_power'] if res_e and res_e[0]['total_power'] else 0.0
    total_energy_kwh = total_power / 1000.0
    total_units = res_c[0]['cnt'] if res_c and res_c[0]['cnt'] else 0
    
    _data = {
        "total_energy_kwh": total_energy_kwh,
        "total_units_produced": total_units
    }
    
    has_data_res = execute_raw(
        "SELECT 1 FROM raw_readings WHERE machine_id = :m AND tag_id = 'power' AND timestamp_utc >= :s AND timestamp_utc <= :e LIMIT 1",
        {"m": machine_id, "s": start, "e": end}
    )
    has_data = bool(has_data_res)
    
    result = compute_energy_per_unit(machine_id, start, end, _data=_data)
    result.has_data = has_data
    return result

@app.get("/health", response_model=HealthResponse)
def health_check():
    """Service health check including DB connectivity status."""
    try:
        execute_raw("SELECT 1")
        return HealthResponse(status="ok", db="connected")
    except Exception as e:
        return {"status": "error", "db": str(e)}
