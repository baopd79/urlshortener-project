from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from sqlalchemy import text

from app.api.v1 import redirect as redirect_module
from app.api.v1.router import router as v1_router
from app.core.database import AsyncSessionLocal, engine
from app.core.redis import connect_redis, disconnect_redis, get_redis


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

app.include_router(v1_router, prefix="/api/v1")
# Redirect route lives at root to keep short URLs clean: GET /{short_code}
app.include_router(redirect_module.router)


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
