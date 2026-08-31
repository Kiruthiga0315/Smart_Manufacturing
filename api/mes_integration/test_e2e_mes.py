import time
import requests
import multiprocessing
import uvicorn
from datetime import datetime, timezone
import logging

from mock_mes_server import app as mock_app
from connector import push_oee, push_quality, push_anomaly, get_sync_status, process_retry_queue, failed_pushes_queue
from analytics.models import OEEResult, QualityPrediction, AnomalyEvent, FeatureContribution

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("e2e_test")

def run_mock_server():
    uvicorn.run(mock_app, host="127.0.0.1", port=8001, log_level="warning")

def test_flow():
    # Start mock server in background
    p = multiprocessing.Process(target=run_mock_server)
    p.start()
    time.sleep(2) # Wait for server to start
    
    try:
        print("\n--- Test 1: Valid OEE Push ---")
        valid_oee = OEEResult(
            machine_id="machine-001",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            planned_production_time_seconds=3600,
            run_time_seconds=3500,
            ideal_cycle_time_seconds=30,
            total_count=100,
            good_count=98,
            availability=0.97,
            performance=0.95,
            quality=0.98,
            oee=0.90,
            has_data=True
        )
        push_oee(valid_oee)
        
        print("\n--- Test 2: OEE Push with has_data=False ---")
        no_data_oee = OEEResult(
            machine_id="machine-002",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            planned_production_time_seconds=3600,
            run_time_seconds=0,
            ideal_cycle_time_seconds=30,
            total_count=0,
            good_count=0,
            availability=0.0,
            performance=0.0,
            quality=0.0,
            oee=0.0,
            has_data=False
        )
        push_oee(no_data_oee)
        
        print("\n--- Test 3: Simulated MES Outage & Retry Logic ---")
        # Turn on simulated outage
        requests.post("http://127.0.0.1:8001/admin/config?simulate_outage=true")
        print("Outage simulated ON")
        
        anomaly = AnomalyEvent(
            machine_id="machine-001",
            tag_id="temperature",
            timestamp=datetime.now(timezone.utc),
            anomaly_score=0.99,
            raw_value=150.0
        )
        # This should fail and be queued
        push_anomaly(anomaly)
        print(f"Sync status: {get_sync_status()}")
        print(f"Items in retry queue: {len(failed_pushes_queue)}")
        
        # Turn off outage
        requests.post("http://127.0.0.1:8001/admin/config?simulate_outage=false")
        print("Outage simulated OFF")
        
        # Process retries (will wait for backoff)
        print("Processing retries (might take a sec due to backoff)...")
        time.sleep(2.5) # Wait past the 2-second initial backoff
        process_retry_queue()
        print(f"Sync status: {get_sync_status()}")
        print(f"Items in retry queue: {len(failed_pushes_queue)}")

    finally:
        p.terminate()
        p.join()

if __name__ == "__main__":
    test_flow()
