import logging
from fastapi import FastAPI, HTTPException, Header, Request, status
from pydantic import BaseModel, Field
from typing import Optional, Any, Dict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mock_mes_server")

app = FastAPI(title="Mock MES Server")

# Configurable behavior for testing outages
mock_config = {
    "simulate_outage": False,
    "simulate_auth_failure": False,
}

@app.post("/admin/config")
def update_config(simulate_outage: bool = False, simulate_auth_failure: bool = False):
    mock_config["simulate_outage"] = simulate_outage
    mock_config["simulate_auth_failure"] = simulate_auth_failure
    return mock_config

@app.post("/api/v1/mes/push")
async def receive_push(request: Request, authorization: Optional[str] = Header(None)):
    if mock_config["simulate_outage"]:
        raise HTTPException(status_code=503, detail="MES Service Unavailable")
        
    if mock_config["simulate_auth_failure"]:
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    if not authorization or authorization != "Bearer mock-mes-token":
        raise HTTPException(status_code=401, detail="Invalid or missing authentication token")
        
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
        
    idempotency_key = payload.get("idempotency_key")
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Missing idempotency_key")
        
    msg_type = payload.get("type", "unknown")
    logger.info(f"Received push [{msg_type}] with key: {idempotency_key}")
    
    # Specific checks (like ensuring no_data isn't pushed as valid 0)
    if msg_type == "oee":
        status_val = payload.get("status")
        oee_val = payload.get("oee")
        if status_val == "no_data" and oee_val is not None:
            logger.warning("Received 'no_data' status but oee field is still present (it should preferably be null, but accepting).")
        if payload.get("has_data") is False and status_val != "no_data":
            logger.error("MES received has_data=false but status was not 'no_data'. This shouldn't happen.")
    
    return {
        "status": "success",
        "received_idempotency_key": idempotency_key,
        "mes_record_id": f"mes-{idempotency_key[:8]}"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)
