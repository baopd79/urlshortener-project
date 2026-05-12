from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.url import URL


class URLRepository:
    """Chỉ nói chuyện với DB — không có business logic."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_code(self, short_code: str) -> URL | None:
        result = await self.session.exec(select(URL).where(URL.short_code == short_code))
        return result.first()

    async def get_by_original_url(self, original_url: str) -> URL | None:
        result = await self.session.exec(
            select(URL).where(URL.original_url == original_url, URL.is_active.is_(True))
        )
        return result.first()

    async def create(self, url: URL) -> URL:
        self.session.add(url)
        await self.session.commit()
        await self.session.refresh(url)
        return url
