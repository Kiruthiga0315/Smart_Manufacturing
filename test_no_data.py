import asyncio
from datetime import datetime, timezone, timedelta
import json

from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def main():
    headers = {"X-API-Key": "test-key-123"}
    
    # Range with data
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=1)).isoformat().replace('+00:00', 'Z')
    end = now.isoformat().replace('+00:00', 'Z')
    
    print("=== Testing Machine 1 (machine-001) ===")
    res_m1 = client.get(f"/oee?machine_id=machine-001&start={start}&end={end}", headers=headers)
    print(json.dumps(res_m1.json(), indent=2))
    
    print("\n=== Testing Dummy Machine (dummy-no-data) ===")
    res_dummy = client.get(f"/oee?machine_id=dummy-no-data&start={start}&end={end}", headers=headers)
    if res_dummy.status_code != 200:
        print(f"Error {res_dummy.status_code}: {res_dummy.text}")
    else:
        print(json.dumps(res_dummy.json(), indent=2))

if __name__ == "__main__":
    main()
