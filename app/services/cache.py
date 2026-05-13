import math
from datetime import datetime, timezone

import redis.asyncio as aioredis

_PREFIX = "url:"


def _key(short_code: str) -> str:
    return f"{_PREFIX}{short_code}"


async def get_cached_url(redis: aioredis.Redis, short_code: str) -> str | None:
    try:
        return await redis.get(_key(short_code))
    except Exception:
        return None  # cache miss — fallback to DB


async def cache_url(
    redis: aioredis.Redis,
    short_code: str,
    original_url: str,
    expires_at: datetime | None,
) -> None:
    if expires_at:
        seconds_left = (expires_at - datetime.now(timezone.utc)).total_seconds()
        ttl = min(86400, max(1, math.floor(seconds_left)))
    else:
        ttl = 86400
    try:
        await redis.set(_key(short_code), original_url, ex=ttl)
    except Exception:
        pass  # best-effort


async def invalidate_url(redis: aioredis.Redis, short_code: str) -> None:
    try:
        await redis.delete(_key(short_code))
    except Exception:
        pass  # best-effort
