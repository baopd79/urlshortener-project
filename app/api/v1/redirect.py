from fastapi import APIRouter, status
from fastapi.responses import RedirectResponse

from app.core.deps import ShortenerServiceDep

router = APIRouter(tags=["redirect"])


@router.get("/{short_code}")
async def redirect_url(short_code: str, service: ShortenerServiceDep) -> RedirectResponse:
    url = await service.resolve(short_code)
    return RedirectResponse(url=url.original_url, status_code=status.HTTP_302_FOUND)
