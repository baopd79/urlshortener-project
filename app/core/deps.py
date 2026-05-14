from typing import Annotated

import redis.asyncio as aioredis
from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.database import get_db
from app.core.redis import get_redis
from app.repositories.url_repo import URLRepository
from app.services.analytics import AnalyticsService
from app.services.shortener import ShortenerService

DbSession = Annotated[AsyncSession, Depends(get_db)]
RedisDep = Annotated[aioredis.Redis, Depends(get_redis)]


def get_url_repo(db: DbSession) -> URLRepository:
    return URLRepository(db)


URLRepoDep = Annotated[URLRepository, Depends(get_url_repo)]


def get_shortener_service(repo: URLRepoDep, redis: RedisDep) -> ShortenerService:
    return ShortenerService(repo, redis)


ShortenerServiceDep = Annotated[ShortenerService, Depends(get_shortener_service)]


def get_analytics_service() -> AnalyticsService:
    return AnalyticsService()


AnalyticsServiceDep = Annotated[AnalyticsService, Depends(get_analytics_service)]
