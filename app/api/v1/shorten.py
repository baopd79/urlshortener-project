from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.schemas.url import ShortenRequest, ShortenResponse
from app.services.shortener import create_short_url

router = APIRouter(tags=["urls"])


@router.post("/shorten", response_model=ShortenResponse, status_code=status.HTTP_201_CREATED)
async def shorten_url(body: ShortenRequest, db: AsyncSession = Depends(get_db)) -> ShortenResponse:
    try:
        url = await create_short_url(db, str(body.url))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    return ShortenResponse(
        short_code=url.short_code,
        short_url=f"{settings.base_url}/{url.short_code}",
        original_url=url.original_url,
        expires_at=url.expires_at,
        created_at=url.created_at,
    )
