from fastapi import APIRouter, Depends, status

from app.core.config import settings
from app.core.deps import get_shortener_service
from app.schemas.url import ShortenRequest, ShortenResponse
from app.services.shortener import ShortenerService

router = APIRouter(tags=["urls"])


@router.post("/shorten", response_model=ShortenResponse, status_code=status.HTTP_201_CREATED)
async def shorten_url(
    body: ShortenRequest,
    service: ShortenerService = Depends(get_shortener_service),
) -> ShortenResponse:
    url = await service.shorten(str(body.url))
    return ShortenResponse(
        short_code=url.short_code,
        short_url=f"{settings.base_url}/{url.short_code}",
        original_url=url.original_url,
        expires_at=url.expires_at,
        created_at=url.created_at,
    )
