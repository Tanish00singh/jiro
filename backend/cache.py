import logging
from typing import Optional
import redis.asyncio as redis
from backend.config import settings

logger = logging.getLogger(__name__)

# Initialize redis connection pool
try:
    redis_client = redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=2.0
    )
except Exception as e:
    logger.error(f"Failed to connect to Redis URL {settings.REDIS_URL}: {e}")
    redis_client = None

async def ping_redis() -> bool:
    """Check if Redis connection is active."""
    if redis_client is None:
        return False
    try:
        await redis_client.ping()
        return True
    except Exception as e:
        logger.error(f"Redis ping failed: {e}")
        return False

async def get_cache(key: str) -> Optional[str]:
    """Retrieve key from Redis cache."""
    if redis_client is None:
        return None
    try:
        return await redis_client.get(key)
    except Exception as e:
        logger.warning(f"Error getting cache for {key}: {e}")
        return None

async def set_cache(key: str, val: str, ttl: int) -> bool:
    """Set key in Redis cache with Time-To-Live (TTL) in seconds."""
    if redis_client is None:
        return False
    try:
        await redis_client.set(key, val, ex=ttl)
        return True
    except Exception as e:
        logger.warning(f"Error setting cache for {key}: {e}")
        return False

async def delete_cache(key: str) -> bool:
    """Delete a key from Redis cache."""
    if redis_client is None:
        return False
    try:
        await redis_client.delete(key)
        return True
    except Exception as e:
        logger.warning(f"Error deleting cache for {key}: {e}")
        return False

async def invalidate_project_cache(project_id: int) -> bool:
    """Invalidate all cached issue list keys for a specific project."""
    if redis_client is None:
        return False
    try:
        # Find keys matching issues:project:project_id:*
        keys = await redis_client.keys(f"issues:project:{project_id}:*")
        if keys:
            await redis_client.delete(*keys)
            logger.info(f"Invalidated {len(keys)} cache keys for project {project_id}")
        return True
    except Exception as e:
        logger.warning(f"Error invalidating cache for project {project_id}: {e}")
        return False
