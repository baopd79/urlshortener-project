import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime

import redis.asyncio as aioredis

_PREFIX = "url:"


@dataclass(frozen=True)
class CachedURL:
    id: int
    original_url: str


def _key(short_code: str) -> str:
    return f"{_PREFIX}{short_code}"


async def get_cached_url(redis: aioredis.Redis, short_code: str) -> CachedURL | None:
    try:
        raw = await redis.get(_key(short_code))
        if not raw:
            return None

        data = json.loads(raw)
        return CachedURL(id=int(data["id"]), original_url=str(data["original_url"]))
    except Exception:
        return None  # cache miss — fallback to DB


async def cache_url(
    redis: aioredis.Redis,
    url_id: int,
    short_code: str,
    original_url: str,
    expires_at: datetime | None,
) -> None:
    if expires_at:
        seconds_left = (expires_at - datetime.now(UTC)).total_seconds()
        ttl = min(86400, max(1, math.floor(seconds_left)))
    else:
        ttl = 86400
    try:
        await redis.set(
            _key(short_code),
            json.dumps({"id": url_id, "original_url": original_url}),
            ex=ttl,
        )
    except Exception:
        pass  # best-effort


async def invalidate_url(redis: aioredis.Redis, short_code: str) -> None:
    try:
        await redis.delete(_key(short_code))
    except Exception:
        pass  # best-effort
