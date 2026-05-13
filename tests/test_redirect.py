import pytest
import redis.asyncio as aioredis
from httpx import AsyncClient


async def _shorten(client: AsyncClient, url: str) -> str:
    resp = await client.post("/api/v1/shorten", json={"url": url})
    assert resp.status_code == 201
    return resp.json()["short_code"]


@pytest.mark.asyncio
async def test_redirect_returns_302(client: AsyncClient) -> None:
    original = "https://example.com/redirect-target"
    code = await _shorten(client, original)

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == original


@pytest.mark.asyncio
async def test_redirect_unknown_code_returns_404(client: AsyncClient) -> None:
    resp = await client.get("/zzzzzzz", follow_redirects=False)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_redirect_populates_redis_cache(
    client: AsyncClient, redis_client: aioredis.Redis
) -> None:
    original = "https://example.com/cache-populate"
    code = await _shorten(client, original)

    await client.get(f"/{code}", follow_redirects=False)

    cached = await redis_client.get(f"url:{code}")
    assert cached == original


@pytest.mark.asyncio
async def test_redirect_served_from_redis_cache(
    client: AsyncClient, redis_client: aioredis.Redis
) -> None:
    """Short code in Redis but NOT in DB → 302 proves Redis is checked first."""
    code = "CACHED1"
    original = "https://example.com/from-cache-only"

    await redis_client.set(f"url:{code}", original, ex=60)

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == original


@pytest.mark.asyncio
async def test_second_redirect_does_not_query_db(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cache hit on redirect 2 → DB is never called (direct proof)."""
    original = "https://example.com/no-db-on-hit"
    code = await _shorten(client, original)

    # Redirect 1 — DB hit, populates cache
    resp1 = await client.get(f"/{code}", follow_redirects=False)
    assert resp1.status_code == 302

    # Make get_by_code raise if called — proves redirect 2 served by cache
    from app.repositories.url_repo import URLRepository

    def _raise(*_args, **_kwargs):
        raise AssertionError("DB must not be queried on cache hit")

    monkeypatch.setattr(URLRepository, "get_by_code", _raise)

    resp2 = await client.get(f"/{code}", follow_redirects=False)
    assert resp2.status_code == 302
    assert resp2.headers["location"] == original
