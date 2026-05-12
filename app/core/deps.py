from typing import Annotated

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.database import get_db
from app.repositories.url_repo import URLRepository
from app.services.shortener import ShortenerService

# --- Type aliases dùng Annotated ---
# Thay vì viết `service: ShortenerService = Depends(get_shortener_service)` mỗi route,
# chỉ cần `service: ShortenerServiceDep`

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_url_repo(db: DbSession) -> URLRepository:
    return URLRepository(db)


URLRepoDep = Annotated[URLRepository, Depends(get_url_repo)]


def get_shortener_service(repo: URLRepoDep) -> ShortenerService:
    return ShortenerService(repo)


ShortenerServiceDep = Annotated[ShortenerService, Depends(get_shortener_service)]
