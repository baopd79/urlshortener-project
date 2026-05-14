from sqlalchemy import update
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.url import URL


class URLRepository:
    """Chỉ nói chuyện với DB — không có business logic, không kiểm soát transaction."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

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
        await self.session.flush()   # gửi SQL lên DB, lấy generated ID — chưa commit
        await self.session.refresh(url)  # đọc server defaults (created_at, ...)
        return url

    async def increment_click_count(self, url_id: int) -> None:
        await self.session.exec(
            update(URL).where(URL.id == url_id).values(click_count=URL.click_count + 1)
        )
