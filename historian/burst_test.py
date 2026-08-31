import asyncio
import time
import json
import redis.asyncio as aioredis
from historian.config import HistorianSettings
from datetime import datetime, timezone

async def publish_backlog():
    settings = HistorianSettings()
    client = aioredis.from_url(settings.redis_url)
    print("Publishing 50,000 messages to Redis...")
    
    pipeline = client.pipeline()
    for i in range(50000):
        payload = {
            "tag_id": f"tag_{i%10}",
            "value": 100.0 + i,
            "unit": "C",
            "source_protocol": "mqtt",
            "machine_id": f"m{i%50}",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "quality": "good"
        }
        pipeline.xadd(settings.redis_stream_key, {"payload": json.dumps(payload)}, maxlen=100000)
        
        if i % 5000 == 0 and i > 0:
            await pipeline.execute()
            print(f"Published {i}")
            
    await pipeline.execute()
    print("Backlog published.")
    await client.aclose()

if __name__ == "__main__":
    asyncio.run(publish_backlog())
