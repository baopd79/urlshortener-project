import secrets
from datetime import UTC, datetime

import redis.asyncio as aioredis

from app.core.exceptions import CodeGenerationError, URLExpiredError, URLNotFoundError
from app.models.url import URL
from app.repositories.url_repo import URLRepository
from app.services.cache import cache_url, get_cached_url

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
CODE_LENGTH = 7


def _generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


class ShortenerService:
    def __init__(self, repo: URLRepository, redis: aioredis.Redis) -> None:
        self.repo = repo
        self.redis = redis

    async def shorten(self, original_url: str) -> URL:
        existing = await self.repo.get_by_original_url(original_url)
        if existing:
            return existing

        for _ in range(3):
            code = _generate_code()
            if not await self.repo.get_by_code(code):
                break
        else:
            raise CodeGenerationError

        url = await self.repo.create(URL(short_code=code, original_url=original_url))
        await self.repo.commit()
        return url

    async def resolve(self, short_code: str) -> URL:
        cached = await get_cached_url(self.redis, short_code)
        if cached:
            return URL(id=cached.id, short_code=short_code, original_url=cached.original_url)

        url = await self.repo.get_by_code(short_code)
        if not url or not url.is_active:
            raise URLNotFoundError
        if url.expires_at and url.expires_at < datetime.now(UTC):
            raise URLExpiredError

        if url.id is not None:
            await cache_url(self.redis, url.id, short_code, url.original_url, url.expires_at)
        return url
