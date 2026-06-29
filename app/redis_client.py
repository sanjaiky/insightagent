"""Redis client connection management."""
import redis.asyncio as redis
from app.config import settings

# Global Redis connection pool
_redis_pool: redis.ConnectionPool = None
_redis_client: redis.Redis = None


async def get_redis() -> redis.Redis:
    """Get Redis client instance."""
    global _redis_client, _redis_pool
    
    if _redis_client is None:
        _redis_pool = redis.ConnectionPool(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            decode_responses=True,
            max_connections=50
        )
        _redis_client = redis.Redis(connection_pool=_redis_pool)
    
    return _redis_client


async def close_redis():
    """Close Redis connection pool."""
    global _redis_client, _redis_pool
    
    if _redis_client:
        await _redis_client.close()
        _redis_client = None
    
    if _redis_pool:
        await _redis_pool.disconnect()
        _redis_pool = None

