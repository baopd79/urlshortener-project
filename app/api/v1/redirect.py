from fastapi import APIRouter, BackgroundTasks, Request, Response, status
from fastapi.responses import RedirectResponse

from app.core.deps import AnalyticsServiceDep, ShortenerServiceDep
from app.middleware.rate_limit import limiter

router = APIRouter(tags=["redirect"])


def _client_ip(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", maxsplit=1)[0].strip() or None
    return request.client.host if request.client else None


@router.get("/{short_code}")
@limiter.limit("60/minute")
async def redirect_url(
    short_code: str,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    service: ShortenerServiceDep,
    analytics: AnalyticsServiceDep,
) -> RedirectResponse:
    url = await service.resolve(short_code)
    if url.id is not None:
        background_tasks.add_task(
            analytics.record_click,
            url.id,
            _client_ip(request),
            request.headers.get("user-agent"),
            request.headers.get("referer"),
        )
    return RedirectResponse(url=url.original_url, status_code=status.HTTP_302_FOUND)
