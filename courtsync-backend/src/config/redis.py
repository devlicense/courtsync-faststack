"""Optional Redis client. If REDIS_URL is blank, we degrade gracefully."""

import redis.asyncio as redis_asyncio

from .settings import settings

_redis: redis_asyncio.Redis | None = None


async def init_redis() -> None:
    """Best-effort connect. Never crashes the app if Redis is unavailable."""
    global _redis

    if not settings.redis_url:
        print("Redis: REDIS_URL not set — running without cache")
        _redis = None
        return

    try:
        _redis = redis_asyncio.from_url(settings.redis_url, decode_responses=True)
        await _redis.ping()
        print("Redis connected")
    except Exception as exc:  # noqa: BLE001
        print(f"Redis connection failed: {exc} — degrading without cache")
        _redis = None


def get_redis() -> redis_asyncio.Redis | None:
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None
