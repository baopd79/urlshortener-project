import pytest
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
