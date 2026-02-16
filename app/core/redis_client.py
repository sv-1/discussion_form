"""
Core infrastructure configuration and dependency primitives.
"""

from redis import Redis

from app.core.config import get_settings

settings = get_settings()


def get_redis_client() -> Redis:
    """
    Get redis client.

    Returns:
        Redis: Result of the operation.

    Example:
        >>> get_redis_client(...)
    """
    return Redis.from_url(settings.redis_url, decode_responses=True)
