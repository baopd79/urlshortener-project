# URL Shortener — Implementation Roadmap

Solo-dev SDLC. Each phase is independently shippable and testable.

---

## Phase 0 — Project Bootstrap

**Goal:** Runnable skeleton, all services connected.

### Tasks
- [ ] `pyproject.toml` — deps: fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, alembic, redis, pydantic-settings, qrcode[pil], slowapi, pytest, httpx, pytest-asyncio, ruff
- [ ] `docker-compose.yml` — services: `api`, `postgres`, `redis`
- [ ] `docker/Dockerfile` — multi-stage: builder + runtime
- [ ] `app/core/config.py` — `pydantic-settings` reads from `.env`
- [ ] `app/core/database.py` — async SQLAlchemy engine + `get_db` dependency
- [ ] `app/core/redis.py` — async Redis client (singleton via lifespan)
- [ ] `app/main.py` — FastAPI app, lifespan (open/close DB pool + Redis)
- [ ] `GET /health` endpoint → `{"status": "ok", "db": true, "redis": true}`
- [ ] `alembic init` + first empty migration

**Definition of Done:** `docker compose up` → `GET /health` returns 200. Alembic can run migrations.

---

## Phase 1 — Core: Shorten + Redirect

**Goal:** The fundamental value proposition works end-to-end.

### Tasks
- [ ] `migrations/versions/001_create_urls.py` — `urls` table
- [ ] `app/models/url.py` — SQLAlchemy model
- [ ] `app/schemas/url.py` — `ShortenRequest`, `ShortenResponse`
- [ ] `app/services/shortener.py`
  - `encode_base62(n: int) -> str` — converts integer ID to 7-char base62
  - `create_short_url(db, original_url, ...) -> URL` — insert + return model
  - `get_url_by_code(db, short_code) -> URL | None`
- [ ] `app/api/v1/shorten.py` — `POST /api/v1/shorten`
- [ ] `app/api/v1/redirect.py` — `GET /{short_code}` (DB only, no cache yet)
- [ ] Tests: `test_shorten.py`, `test_redirect.py` (basic happy path + 404)

**Definition of Done:** Can shorten a URL and be redirected. Duplicate URLs return same code.

---

## Phase 2 — Cache Layer

**Goal:** Redirect reads from Redis; DB is only hit on cache miss.

### Tasks
- [ ] `app/services/cache.py`
  - `get_cached_url(redis, short_code) -> str | None`
  - `cache_url(redis, short_code, original_url, ttl_seconds)`
  - `invalidate_url(redis, short_code)`
- [ ] Update `redirect.py` — Redis → PostgreSQL fallback flow (see ARCHITECTURE.md §5)
- [ ] Cache TTL logic: `min(86400, seconds_until_expiry)` when `expires_at` is set
- [ ] Tests: verify Redis is populated after first redirect, second redirect does not hit DB

**Definition of Done:** Second redirect to same code does not query PostgreSQL.

---

## Phase 3 — Async Click Tracking

**Goal:** Every redirect records a click without adding latency.

### Tasks
- [ ] `migrations/versions/002_create_clicks.py` — `clicks` table
- [ ] `app/models/click.py` — SQLAlchemy model
- [ ] `app/services/analytics.py` — `record_click(url_id, ip, user_agent, referer)`
- [ ] Wire `BackgroundTasks` in `redirect.py`
  - `background_tasks.add_task(record_click, ...)`
  - Also increment `urls.click_count` (UPDATE ... SET click_count = click_count + 1)
- [ ] Tests: redirect completes 302, then assert click row exists in DB

**Definition of Done:** Click appears in `clicks` table after redirect; redirect latency unaffected.

---

## Phase 4 — Rate Limiting

**Goal:** Abuse prevention with proper response headers.

### Tasks
- [ ] `app/middleware/rate_limit.py` — `slowapi` limiter with Redis storage
- [ ] Apply limits per endpoint (see ARCHITECTURE.md §6)
- [ ] Custom `429` exception handler — return JSON + `Retry-After` header
- [ ] Tests: `test_rate_limit.py` — hammer endpoint, assert 429 on N+1 request, check headers

**Definition of Done:** 11th shorten request from same IP in 1 minute → 429 with correct headers.

---

## Phase 5 — Custom Slug + Expiry

**Goal:** Users can control their short code and set a TTL.

### Tasks
- [ ] Update `ShortenRequest` schema — optional `custom_slug` (validator: regex `[a-zA-Z0-9_-]{3,50}`)
- [ ] Update `ShortenRequest` schema — optional `expires_at` (validator: must be future datetime)
- [ ] Update `create_short_url()` — handle custom slug + conflict detection
- [ ] Update redirect logic — check `expires_at` and `is_active` before redirect
- [ ] `DELETE /api/v1/url/{short_code}` — soft delete, invalidate Redis cache
- [ ] Tests: custom slug happy path, conflict 409, expired URL 410, delete + verify cache cleared

**Definition of Done:** All acceptance criteria from SPEC.md F6 pass.

---

## Phase 6 — Analytics Endpoint

**Goal:** Return aggregated click data for a short URL.

### Tasks
- [ ] `app/schemas/analytics.py` — `AnalyticsResponse`, `DailyClick`, etc.
- [ ] `app/services/analytics.py` — `get_analytics(db, short_code) -> AnalyticsResponse`
  - Total clicks (from `urls.click_count`)
  - Clicks per day last 30 days (`GROUP BY DATE(clicked_at)`)
  - Top 10 referers (`GROUP BY referer ORDER BY count DESC`)
  - Top 10 user agents
- [ ] `app/api/v1/analytics.py` — `GET /api/v1/analytics/{short_code}`
- [ ] Tests: insert known clicks, assert correct aggregation in response

**Definition of Done:** Analytics endpoint returns correct counts matching inserted test data.

---

## Phase 7 — QR Code

**Goal:** Generate a PNG QR code for any valid short URL.

### Tasks
- [ ] `app/services/qr.py` — `generate_qr(url: str, size: int) -> bytes`
  - Use `qrcode` library, render to PNG with Pillow
- [ ] `app/api/v1/qr.py` — `GET /api/v1/qr/{short_code}?size=300`
  - Lookup URL (same active/expiry check as redirect)
  - Return `StreamingResponse(image_bytes, media_type="image/png")`
- [ ] Validate `size` param: 100–1000, default 300
- [ ] Tests: endpoint returns 200 with `Content-Type: image/png`, valid PNG bytes

**Definition of Done:** Browser can load the QR endpoint and display a scannable QR code.

---

## Phase 8 — Hardening & Polish

**Goal:** Production-quality code, complete test coverage.

### Tasks
- [ ] `conftest.py` — isolated test DB (rolls back each test in transaction)
- [ ] `docker-compose.test.yml` — separate postgres/redis for CI
- [ ] Integration test: full flow (shorten → redirect → analytics → QR → delete)
- [ ] `ruff` lint + format clean pass
- [ ] `mypy` (optional but good for portfolio)
- [ ] `.env.example` documented
- [ ] `README.md` — project overview, quick start (`docker compose up`), API examples with curl
- [ ] OpenAPI docs verified at `/docs`

**Definition of Done:** `pytest` green, `docker compose up` → all features work from README curl examples.

---

## Phase Order Dependency

```
Phase 0 → Phase 1 → Phase 2 → Phase 3
                              ↓
                          Phase 4
                          Phase 5 (can be done in parallel with 4)
                          Phase 6 (depends on Phase 3)
                          Phase 7 (independent after Phase 0)
                              ↓
                          Phase 8
```

---

## Testing Strategy

| Test Type | Tool | Scope |
|-----------|------|-------|
| Unit | pytest | Services in isolation (base62, cache logic, QR generation) |
| Integration | pytest + httpx ASGI transport | Full HTTP request through FastAPI to real test DB + Redis |
| No mocks for DB/Redis | — | Tests use real containers via docker-compose.test.yml |

**Rule:** DB and Redis are never mocked. A fake in-memory DB would miss constraint violations and query bugs.

---

## Key Metrics to Demo in Portfolio

- Redirect p99 latency with cache hit (show Redis hit logs)
- Rate limiting in action (curl loop → 429)
- Analytics JSON response
- QR code rendered in browser
- OpenAPI docs at `/docs`
