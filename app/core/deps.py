from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.database import get_db
from app.repositories.url_repo import URLRepository
from app.services.shortener import ShortenerService


def get_url_repo(db: AsyncSession = Depends(get_db)) -> URLRepository:
    return URLRepository(db)


def get_shortener_service(
    repo: URLRepository = Depends(get_url_repo),
) -> ShortenerService:
    return ShortenerService(repo)
