import json

import pytest
import redis.asyncio as aioredis
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.click import Click
from app.models.url import URL


async def _shorten(client: AsyncClient, url: str) -> str:
    resp = await client.post("/api/v1/shorten", json={"url": url})
    assert resp.status_code == 201
    return resp.json()["short_code"]


async def _get_url(db_session: AsyncSession, code: str) -> URL:
    result = await db_session.exec(select(URL).where(URL.short_code == code))
    url = result.one()
    return url


async def _get_clicks(db_session: AsyncSession, url_id: int) -> list[Click]:
    result = await db_session.exec(select(Click).where(Click.url_id == url_id))
    return list(result.all())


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
    assert cached is not None
    data = json.loads(cached)
    assert data["original_url"] == original
    assert isinstance(data["id"], int)


@pytest.mark.asyncio
async def test_redirect_served_from_redis_cache(
    client: AsyncClient, redis_client: aioredis.Redis, db_session: AsyncSession
) -> None:
    """Short code in Redis but NOT in DB → 302 proves Redis is checked first."""
    original = "https://example.com/from-cache-only"
    code = await _shorten(client, original)
    url = await _get_url(db_session, code)
    assert url.id is not None

    await redis_client.set(
        f"url:{code}",
        json.dumps({"id": url.id, "original_url": original}),
        ex=60,
    )

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == original


@pytest.mark.asyncio
async def test_redirect_records_click_and_increments_count(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    original = "https://example.com/click-tracking"
    code = await _shorten(client, original)

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302

    url = await _get_url(db_session, code)
    assert url.id is not None
    clicks = await _get_clicks(db_session, url.id)
    assert len(clicks) == 1
    assert url.click_count == 1


@pytest.mark.asyncio
async def test_redirect_cache_hit_records_click_without_resolve_db_lookup(
    client: AsyncClient,
    redis_client: aioredis.Redis,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = "https://example.com/cache-hit-click"
    code = await _shorten(client, original)
    url = await _get_url(db_session, code)
    assert url.id is not None

    await redis_client.set(
        f"url:{code}",
        json.dumps({"id": url.id, "original_url": original}),
        ex=60,
    )

    from app.repositories.url_repo import URLRepository

    def _raise(*_args, **_kwargs):
        raise AssertionError("DB must not be queried to resolve a cache hit")

    monkeypatch.setattr(URLRepository, "get_by_code", _raise)

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == original

    clicks = await _get_clicks(db_session, url.id)
    assert len(clicks) == 1


@pytest.mark.asyncio
async def test_multiple_redirects_record_multiple_clicks_and_count(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    original = "https://example.com/multiple-clicks"
    code = await _shorten(client, original)

    resp1 = await client.get(f"/{code}", follow_redirects=False)
    resp2 = await client.get(f"/{code}", follow_redirects=False)
    assert resp1.status_code == 302
    assert resp2.status_code == 302

    url = await _get_url(db_session, code)
    assert url.id is not None
    clicks = await _get_clicks(db_session, url.id)
    assert len(clicks) == 2
    assert url.click_count == 2


@pytest.mark.asyncio
async def test_redirect_records_forwarded_ip_user_agent_and_referer(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    original = "https://example.com/click-metadata"
    code = await _shorten(client, original)

    resp = await client.get(
        f"/{code}",
        follow_redirects=False,
        headers={
            "X-Forwarded-For": "203.0.113.7, 10.0.0.1",
            "User-Agent": "phase3-test-agent",
            "Referer": "https://example.com/source",
        },
    )
    assert resp.status_code == 302

    url = await _get_url(db_session, code)
    assert url.id is not None
    clicks = await _get_clicks(db_session, url.id)
    assert len(clicks) == 1
    click = clicks[0]
    assert str(click.ip_address) == "203.0.113.7"
    assert click.user_agent == "phase3-test-agent"
    assert click.referer == "https://example.com/source"


@pytest.mark.asyncio
async def test_redirect_served_from_redis_cache_legacy_raw_values_are_ignored(
    client: AsyncClient, redis_client: aioredis.Redis
) -> None:
    code = "CACHED1"
    original = "https://example.com/from-cache-only"

    await redis_client.set(f"url:{code}", original, ex=60)

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 404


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


@pytest.mark.asyncio
async def test_redirect_rate_limit_returns_429_with_retry_after(client: AsyncClient) -> None:
    original = "https://example.com/redirect-rate-limit"
    code = await _shorten(client, original)
    headers = {"X-Forwarded-For": "198.51.100.20"}

    for _ in range(60):
        resp = await client.get(f"/{code}", follow_redirects=False, headers=headers)
        assert resp.status_code == 302

    resp = await client.get(f"/{code}", follow_redirects=False, headers=headers)

    assert resp.status_code == 429
    assert resp.headers["retry-after"].isdigit()
    assert resp.json()["error"] == "RATE_LIMIT_EXCEEDED"
