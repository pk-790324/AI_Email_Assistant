
import redis

from app.config import REDIS_URL

redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True
)


def check_redis_connection():

    try:
        return redis_client.ping()

    except redis.RedisError:
        return False
