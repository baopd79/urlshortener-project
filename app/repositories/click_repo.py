from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.click import Click


class ClickRepository:
    """DB-only repository for click events."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def commit(self) -> None:
        await self.session.commit()

    async def create(self, click: Click) -> Click:
        self.session.add(click)
        await self.session.flush()
        await self.session.refresh(click)
        return click
