from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.shortener import get_url_by_code

router = APIRouter(tags=["redirect"])


@router.get("/{short_code}")
async def redirect_url(short_code: str, db: AsyncSession = Depends(get_db)) -> RedirectResponse:
    url = await get_url_by_code(db, short_code)

    if url is None or not url.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="URL not found")

    if url.expires_at and url.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="URL has expired")

    return RedirectResponse(url=url.original_url, status_code=status.HTTP_302_FOUND)
