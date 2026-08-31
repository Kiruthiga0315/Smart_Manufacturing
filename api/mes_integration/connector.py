import os
import uuid
import time
import requests
import logging
from typing import Any, Dict
from requests.exceptions import RequestException
from analytics.models import OEEResult, QualityPrediction, AnomalyEvent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mes_connector")

# Configuration (could be loaded from env vars)
MES_ENDPOINT = os.getenv("MES_ENDPOINT", "http://127.0.0.1:8001/api/v1/mes/push")
MES_API_TOKEN = os.getenv("MES_API_TOKEN", "mock-mes-token")
MAX_RETRIES = 3

# In-memory queue for failed pushes (in a real app, use Redis/Celery/RabbitMQ)
failed_pushes_queue = []

# Status flag for health checks
sync_degraded = False

def get_sync_status() -> str:
    return "degraded" if sync_degraded else "ok"

def push_to_mes(payload: Dict[str, Any], attempt: int = 1) -> bool:
    global sync_degraded
    headers = {
        "Authorization": f"Bearer {MES_API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(MES_ENDPOINT, json=payload, headers=headers, timeout=5)
        response.raise_for_status()
        
        # Success
        logger.info(f"Successfully pushed {payload.get('type')} to MES. Key: {payload.get('idempotency_key')}")
        if sync_degraded:
            logger.info("MES sync restored.")
            sync_degraded = False
        return True
        
    except RequestException as e:
        logger.error(f"Failed to push {payload.get('type')} to MES (attempt {attempt}). Key: {payload.get('idempotency_key')}. Error: {str(e)}")
        sync_degraded = True
        return False

def queue_for_retry(payload: Dict[str, Any]):
    # Simple in-memory queue for demo purposes
    failed_pushes_queue.append({"payload": payload, "attempts": 1, "next_retry": time.time() + 2})
    logger.info(f"Queued payload {payload.get('type')} for retry. Key: {payload.get('idempotency_key')}. Queue size: {len(failed_pushes_queue)}")

def process_retry_queue():
    global sync_degraded
    current_time = time.time()
    retry_list = [item for item in failed_pushes_queue if item["next_retry"] <= current_time]
    
    for item in retry_list:
        failed_pushes_queue.remove(item)
        success = push_to_mes(item["payload"], attempt=item["attempts"] + 1)
        if not success:
            if item["attempts"] < MAX_RETRIES:
                item["attempts"] += 1
                item["next_retry"] = current_time + (2 ** item["attempts"])  # Exponential backoff
                failed_pushes_queue.append(item)
            else:
                logger.error(f"Max retries reached for payload {item['payload'].get('idempotency_key')}. Dropping.")
                
    if not failed_pushes_queue and not sync_degraded:
         sync_degraded = False

def push_oee(oee_result: OEEResult) -> bool:
    """Push OEE data to MES. Skips if has_data=False unless configured otherwise, or pushes as no_data."""
    idempotency_key = str(uuid.uuid4())
    
    payload = {
        "idempotency_key": idempotency_key,
        "type": "oee",
        "machine_id": oee_result.machine_id,
        "start_time": oee_result.start_time.isoformat(),
        "end_time": oee_result.end_time.isoformat(),
        "has_data": oee_result.has_data
    }
    
    if not oee_result.has_data:
        # Do not silently push a 0% OEE as if it were a real measurement
        payload["status"] = "no_data"
        # Optional: we can include the 0s or omit them, but status clearly says no_data
        payload["oee"] = None 
        logger.info(f"OEE has_data=False for {oee_result.machine_id}. Pushing with status='no_data'.")
    else:
        payload["status"] = "valid"
        payload["oee"] = oee_result.oee
        payload["availability"] = oee_result.availability
        payload["performance"] = oee_result.performance
        payload["quality"] = oee_result.quality
        
    success = push_to_mes(payload)
    if not success:
        queue_for_retry(payload)
    return success

def push_quality(prediction: QualityPrediction, machine_id: str, batch_id: str) -> bool:
    idempotency_key = str(uuid.uuid4())
    payload = {
        "idempotency_key": idempotency_key,
        "type": "quality",
        "machine_id": machine_id,
        "batch_id": batch_id,
        "has_data": prediction.has_data
    }
    
    if not prediction.has_data:
        payload["status"] = "no_data"
    else:
        payload["status"] = "valid"
        payload["defect_probability"] = prediction.defect_probability
        payload["top_features"] = [
            {"feature": f.feature, "importance": f.importance} for f in prediction.top_features
        ]
        
    success = push_to_mes(payload)
    if not success:
        queue_for_retry(payload)
    return success

def push_anomaly(event: AnomalyEvent) -> bool:
    idempotency_key = str(uuid.uuid4())
    payload = {
        "idempotency_key": idempotency_key,
        "type": "anomaly",
        "machine_id": event.machine_id,
        "tag_id": event.tag_id,
        "timestamp": event.timestamp.isoformat(),
        "anomaly_score": event.anomaly_score,
        "raw_value": event.raw_value
    }
    
    success = push_to_mes(payload)
    if not success:
        queue_for_retry(payload)
    return success
