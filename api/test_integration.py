import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timezone, timedelta
from main import app
import time

client = TestClient(app)

API_KEY = "test-key-123"
HEADERS = {"X-API-Key": API_KEY}
BAD_HEADERS = {"X-API-Key": "wrong-key"}

def test_auth_rejection():
    # Use a protected endpoint with valid params to ensure it's not failing on 422
    start_dt = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    params = {"machine_id": "machine-001", "start": start_dt, "end": end_dt}
    
    # Missing header
    res1 = client.get("/oee", params=params)
    assert res1.status_code in [401, 403], f"Expected 401/403, got {res1.status_code}"
    assert "detail" in res1.json()
    
    # Wrong header
    res2 = client.get("/oee", params=params, headers=BAD_HEADERS)
    assert res2.status_code in [401, 403], f"Expected 401/403, got {res2.status_code}"
    assert "detail" in res2.json()

def test_health():
    start_t = time.perf_counter()
    response = client.get("/health")
    latency = time.perf_counter() - start_t
    print(f"\nHealth Latency: {latency*1000:.2f}ms")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert latency < 0.5, f"Health missed 500ms target (took {latency*1000:.2f}ms)"

def test_oee_latency():
    start_t = time.perf_counter()
    start_dt = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    
    response = client.get(
        "/oee",
        params={"machine_id": "machine-001", "start": start_dt, "end": end_dt},
        headers=HEADERS
    )
    latency = time.perf_counter() - start_t
    
    print(f"\nOEE Latency: {latency*1000:.2f}ms")
    assert response.status_code == 200, response.text
    assert latency < 0.5, f"OEE missed 500ms target (took {latency*1000:.2f}ms)"

def test_anomalies_latency():
    start_t = time.perf_counter()
    start_dt = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    
    response = client.get(
        "/anomalies",
        params={"machine_id": "machine-001", "start": start_dt, "end": end_dt},
        headers=HEADERS
    )
    latency = time.perf_counter() - start_t
    
    print(f"\nAnomalies Latency: {latency*1000:.2f}ms")
    assert response.status_code == 200, response.text
    assert latency < 0.5, f"Anomalies missed 500ms target (took {latency*1000:.2f}ms)"

def test_quality_prediction_latency():
    start_t = time.perf_counter()
    response = client.get("/quality-prediction", params={"machine_id": "machine-001", "batch_id": "batch-001"}, headers=HEADERS)
    latency = time.perf_counter() - start_t
    
    print(f"\nQuality Prediction Latency: {latency*1000:.2f}ms")
    assert response.status_code == 200, response.text
    assert latency < 0.5, f"Quality Prediction missed 500ms target (took {latency*1000:.2f}ms)"

def test_bottleneck_latency():
    start_t = time.perf_counter()
    start_dt = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    
    response = client.get("/bottleneck", params={"line_id": "line-001", "start": start_dt, "end": end_dt}, headers=HEADERS)
    latency = time.perf_counter() - start_t
    
    print(f"\nBottleneck Latency: {latency*1000:.2f}ms")
    assert response.status_code == 200, response.text
    assert latency < 0.5, f"Bottleneck missed 500ms target (took {latency*1000:.2f}ms)"

def test_energy_latency():
    start_t = time.perf_counter()
    start_dt = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    
    response = client.get("/energy", params={"machine_id": "machine-001", "start": start_dt, "end": end_dt}, headers=HEADERS)
    latency = time.perf_counter() - start_t
    
    print(f"\nEnergy Latency: {latency*1000:.2f}ms")
    assert response.status_code == 200, response.text
    assert latency < 0.5, f"Energy missed 500ms target (took {latency*1000:.2f}ms)"

def test_404_machine():
    start_dt = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    response = client.get("/oee", params={"machine_id": "invalid-machine", "start": start_dt, "end": end_dt}, headers=HEADERS)
    assert response.status_code == 404, response.text
    err_body = response.json()
    assert "detail" in err_body
    assert type(err_body["error"]) is str

def test_90_days_limit():
    start_dt = (datetime.now(timezone.utc) - timedelta(days=95)).isoformat()
    end_dt = datetime.now(timezone.utc).isoformat()
    response = client.get("/oee", params={"machine_id": "machine-001", "start": start_dt, "end": end_dt}, headers=HEADERS)
    assert response.status_code == 400, response.text
    err_body = response.json()
    assert "detail" in err_body
    assert type(err_body["error"]) is str

if __name__ == "__main__":
    pytest.main(["-s", __file__])
