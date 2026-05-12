from fastapi import APIRouter, Depends, status
from fastapi.responses import RedirectResponse

from app.core.deps import get_shortener_service
from app.services.shortener import ShortenerService

router = APIRouter(tags=["redirect"])


@router.get("/{short_code}")
async def redirect_url(
    short_code: str,
    service: ShortenerService = Depends(get_shortener_service),
) -> RedirectResponse:
    url = await service.resolve(short_code)
    return RedirectResponse(url=url.original_url, status_code=status.HTTP_302_FOUND)
