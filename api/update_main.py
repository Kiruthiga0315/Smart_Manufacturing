import re

with open("main.py", "r") as f:
    content = f.read()

# Add Query import
content = content.replace("from fastapi import FastAPI, Request, HTTPException, Security, Depends, status", "from fastapi import FastAPI, Request, HTTPException, Security, Depends, status, Query")


# Update OEE
oee_old = """def get_oee(start: datetime, end: datetime, machine_id: Optional[str] = None, line_id: Optional[str] = None, api_key: str = Depends(verify_api_key)):
    \"\"\"Get OEE breakdown (availability, performance, quality, overall) for a given scope and time range.\"\"\""""
oee_new = """def get_oee(
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    machine_id: Optional[str] = Query(None, description="Specific machine identifier", example="machine-001"),
    line_id: Optional[str] = Query(None, description="Specific line identifier (optional if machine_id is provided)", example="line-001"),
    api_key: str = Depends(verify_api_key)
):
    \"\"\"Get OEE breakdown (availability, performance, quality, overall) for a given scope and time range.
    
    If no data exists for the queried machine and time scope, the endpoint will return an OEEResult object 
    with all metrics (availability, performance, quality, oee) safely zeroed out (0.0), rather than throwing a 404 error.
    \"\"\""""
content = content.replace(oee_old, oee_new)


# Update Quality Prediction
qp_old = """def get_quality_prediction(machine_id: str, batch_id: str, api_key: str = Depends(verify_api_key)):
    \"\"\"Get current defect probability + top contributing features for the active/specified batch.\"\"\""""
qp_new = """def get_quality_prediction(
    machine_id: str = Query(..., description="Specific machine identifier", example="machine-001"),
    batch_id: str = Query(..., description="Active or historical batch identifier", example="batch-001"),
    api_key: str = Depends(verify_api_key)
):
    \"\"\"Get current defect probability + top contributing features for the active/specified batch.
    
    **Computation:** This metric is computed by aggregating historical telemetry (averaging temperature, pressure, vibration) 
    recorded during the specified batch's duration, which is then fed into a pre-trained classification model (e.g. LightGBM) 
    to yield a defect probability.
    
    **Empty Data:** If the batch exists in the database but has no telemetry data yet, the underlying aggregation yields zeroes. 
    The endpoint will still return a successful 200 response with a prediction based on these zero-state baselines, rather than a 404.
    \"\"\""""
content = content.replace(qp_old, qp_new)


# Update Anomalies
ano_old = """def get_anomalies(machine_id: str, start: datetime, end: datetime, api_key: str = Depends(verify_api_key)):
    \"\"\"List of anomaly events in range.\"\"\""""
ano_new = """def get_anomalies(
    machine_id: str = Query(..., description="Specific machine identifier", example="machine-001"),
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    api_key: str = Depends(verify_api_key)
):
    \"\"\"List of anomaly events in range.
    
    **Empty Data:** If no anomalies occurred in the specified time frame for the machine, the endpoint will 
    successfully return an empty list `[]` rather than returning a 404 error.
    \"\"\""""
content = content.replace(ano_old, ano_new)


# Update Bottleneck
bot_old = """def get_bottleneck(line_id: str, start: datetime, end: datetime, api_key: str = Depends(verify_api_key)):
    \"\"\"Identified constraining machine + supporting utilization data.\"\"\""""
bot_new = """def get_bottleneck(
    line_id: str = Query(..., description="Specific line identifier", example="line-001"),
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    api_key: str = Depends(verify_api_key)
):
    \"\"\"Identified constraining machine + supporting utilization data.
    
    **Empty Data:** If there is no production data for the line within the timeframe, it will return a `BottleneckResult` 
    indicating an empty or dummy machine as the bottleneck, with `0.0` actual cycle times across all machines.
    \"\"\""""
content = content.replace(bot_old, bot_new)


# Update Energy
en_old = """def get_energy(machine_id: str, start: datetime, end: datetime, api_key: str = Depends(verify_api_key)):
    \"\"\"Energy-per-unit trend.\"\"\""""
en_new = """def get_energy(
    machine_id: str = Query(..., description="Specific machine identifier", example="machine-001"),
    start: datetime = Query(..., description="Start of the time range (ISO 8601)", example="2026-08-01T00:00:00Z"),
    end: datetime = Query(..., description="End of the time range (ISO 8601)", example="2026-08-02T00:00:00Z"),
    api_key: str = Depends(verify_api_key)
):
    \"\"\"Energy-per-unit trend.
    
    **Computation:** The energy metric is computed by querying the sum of raw 'power' readings (converted to kWh) 
    and dividing it by the total count of 'part_count' readings generated within the specific time range.
    
    **Empty Data:** If no parts were produced or no energy was consumed in the window, it safely returns 
    `0.0` kWh/unit (avoiding divide-by-zero errors) rather than raising an exception.
    \"\"\""""
content = content.replace(en_old, en_new)

with open("main.py", "w") as f:
    f.write(content)
print("Updated main.py")
