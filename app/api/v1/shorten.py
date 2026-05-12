from fastapi import APIRouter, status

from app.core.config import settings
from app.core.deps import ShortenerServiceDep
from app.schemas.url import ShortenRequest, ShortenResponse

router = APIRouter(tags=["urls"])


@router.post("/shorten", response_model=ShortenResponse, status_code=status.HTTP_201_CREATED)
async def shorten_url(body: ShortenRequest, service: ShortenerServiceDep) -> ShortenResponse:
    url = await service.shorten(str(body.url))
    return ShortenResponse(
        short_code=url.short_code,
        short_url=f"{settings.base_url}/{url.short_code}",
        original_url=url.original_url,
        expires_at=url.expires_at,
        created_at=url.created_at,
    )
