import logging
from collections.abc import Callable

from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.click import Click
from app.repositories.click_repo import ClickRepository
from app.repositories.url_repo import URLRepository

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], AsyncSession]


class AnalyticsService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | SessionFactory = AsyncSessionLocal,
    ) -> None:
        self.session_factory = session_factory

    async def record_click(
        self,
        url_id: int,
        ip_address: str | None,
        user_agent: str | None,
        referer: str | None,
    ) -> None:
        try:
            async with self.session_factory() as session:
                click_repo = ClickRepository(session)
                url_repo = URLRepository(session)

                await click_repo.create(
                    Click(
                        url_id=url_id,
                        ip_address=ip_address,
                        user_agent=user_agent,
                        referer=referer,
                    )
                )
                await url_repo.increment_click_count(url_id)
                await click_repo.commit()
        except Exception:
            logger.exception("Failed to record click for url_id=%s", url_id)
