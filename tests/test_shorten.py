import re

import pytest
from httpx import AsyncClient

BASE62_RE = re.compile(r"^[0-9a-zA-Z]{7}$")


@pytest.mark.asyncio
async def test_shorten_valid_url(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/shorten", json={"url": "https://example.com/long/path"})
    assert resp.status_code == 201
    data = resp.json()
    assert BASE62_RE.match(data["short_code"]), f"Expected 7-char base62, got: {data['short_code']}"
    assert data["short_url"].endswith(data["short_code"])
    assert data["original_url"] == "https://example.com/long/path"
    assert data["expires_at"] is None


@pytest.mark.asyncio
async def test_shorten_duplicate_url_returns_same_code(client: AsyncClient) -> None:
    url = "https://example.com/duplicate"
    resp1 = await client.post("/api/v1/shorten", json={"url": url})
    resp2 = await client.post("/api/v1/shorten", json={"url": url})
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    assert resp1.json()["short_code"] == resp2.json()["short_code"]


@pytest.mark.asyncio
async def test_shorten_invalid_url_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/shorten", json={"url": "not-a-url"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_shorten_missing_scheme_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/shorten", json={"url": "example.com/path"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_shorten_rate_limit_returns_429_with_retry_after(client: AsyncClient) -> None:
    headers = {"X-Forwarded-For": "198.51.100.10"}

    for index in range(10):
        resp = await client.post(
            "/api/v1/shorten",
            json={"url": f"https://example.com/rate-limit-{index}"},
            headers=headers,
        )
        assert resp.status_code == 201

    resp = await client.post(
        "/api/v1/shorten",
        json={"url": "https://example.com/rate-limit-11"},
        headers=headers,
    )

    assert resp.status_code == 429
    assert resp.headers["retry-after"].isdigit()
    assert resp.json()["error"] == "RATE_LIMIT_EXCEEDED"
