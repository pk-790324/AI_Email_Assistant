
import os
import redis

# 1. Read Redis connection URL
REDIS_URL = os.getenv(
    "REDIS_URL",
    f"redis://localhost:{os.getenv('REDIS_PORT', '6380')}/0"
)

# 2. Create Redis client
redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True
)

# 3. Test Redis connection
def check_redis_connection():

    try:
        return redis_client.ping()

    except redis.RedisError:
        return False
