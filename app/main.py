import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from app.api.v1 import redirect as redirect_module
from app.api.v1.router import router as v1_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.exceptions import AppException, app_exception_handler
from app.core.redis import connect_redis, disconnect_redis, get_redis
from app.middleware.rate_limit import limiter, rate_limit_exceeded_handler

logging.basicConfig(level=settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await connect_redis()
    yield
    await disconnect_redis()
    await engine.dispose()


app = FastAPI(
    title="URL Shortener",
    description=(
        "High-performance URL shortening service with rate limiting, "
        "Redis caching, and async click analytics."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)  # type: ignore[arg-type]

# Specific routes trước — redirect router cuối cùng vì /{short_code} là catch-all
app.include_router(v1_router, prefix="/api/v1")


@app.get("/health", tags=["system"])
async def health() -> dict:
    db_ok = False
    redis_ok = False

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    try:
        await get_redis().ping()
        redis_ok = True
    except Exception:
        pass

    return {"status": "ok", "db": db_ok, "redis": redis_ok}


# Redirect router cuối cùng — /{short_code} match mọi path còn lại
app.include_router(redirect_module.router)
