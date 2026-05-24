# URL Shortener — Implementation Roadmap

Solo-dev SDLC. Each phase is independently shippable and testable.

---

## Phase 0 — Project Bootstrap ✅

**Goal:** Runnable skeleton, all services connected.

### Done
- [x] `pyproject.toml` — deps với `uv`, `[dependency-groups].dev`
- [x] `docker-compose.yml` — services: `api`, `postgres:16`, `redis:7` với healthchecks
- [x] `docker/Dockerfile` — `FROM uv:python3.12-bookworm-slim`, `uv sync --frozen --no-dev`
- [x] `app/core/config.py` — `pydantic-settings` đọc từ `.env`
- [x] `app/core/database.py` — async engine + SQLModel `AsyncSession`
- [x] `app/core/redis.py` — async Redis client singleton
- [x] `app/main.py` — FastAPI app, lifespan, routers (redirect CUỐI CÙNG)
- [x] `GET /health` → `{"status": "ok", "db": true, "redis": true}`
- [x] Alembic configured với `SQLModel.metadata`, async engine
- [x] `Makefile` — make up/down/build/migrate/test/lint/format

**Definition of Done:** ✅ `make up` → `GET /health` returns 200.

---

## Phase 1 — Core: Shorten + Redirect ✅

**Goal:** The fundamental value proposition works end-to-end.

### Done
- [x] `app/models/url.py` — SQLModel `table=True`, `__table_args__` indexes
- [x] `app/schemas/url.py` — `ShortenRequest` (Input), `ShortenResponse` (Output) tách biệt
- [x] `app/repositories/url_repo.py` — `URLRepository`: `flush()` không `commit()`, expose `commit()`
- [x] `app/services/shortener.py` — `ShortenerService`: `shorten()`, `resolve()`, raise AppException
- [x] `app/core/deps.py` — `Annotated` DI chain: `DbSession → URLRepoDep → ShortenerServiceDep`
- [x] `app/core/exceptions.py` — `AppException` base class + subclasses + single handler
- [x] `app/api/v1/shorten.py` — `POST /api/v1/shorten` (thin route)
- [x] `app/api/v1/redirect.py` — `GET /{short_code}` (DB only, no cache yet)
- [x] Tests: `test_shorten.py` (4 cases), `test_redirect.py` (2 cases)

**Definition of Done:** ✅ Shorten a URL và redirect. Duplicate URLs return same code.

**Lệnh để apply:**
```bash
make up
make migrate     # alembic upgrade head → tạo bảng urls
```

---

## Phase 2 — Cache Layer ✅

**Goal:** Redirect đọc từ Redis; DB chỉ bị hit khi cache miss.

### Done
- [x] `app/services/cache.py` — `get_cached_url`, `cache_url`, `invalidate_url` (fail-open: Redis error → DB fallback, cache write/delete best-effort)
- [x] `app/core/deps.py` — `RedisDep = Annotated[Redis, Depends(get_redis)]`
- [x] `ShortenerService.resolve()` — Redis → PostgreSQL fallback, write-through cache sau DB hit
- [x] Cache TTL: `min(86400, floor(seconds_until_expiry))` khi có `expires_at`, default 24h
- [x] Tests: populate cache sau redirect 1; seed Redis trực tiếp → redirect 302 mà không có DB entry; monkeypatch `get_by_code` raise → redirect 2 vẫn 302

**Definition of Done:** ✅ Second redirect đến cùng code không query PostgreSQL.

**pytest config fix:** `asyncio_default_test_loop_scope = "session"` (pytest-asyncio 1.x) — giữ tests + fixtures trên cùng 1 session event loop, tránh "Future attached to a different loop" với shared Redis connection pool.

**Lệnh để apply:**
```bash
make up
make migrate     # đã chạy từ Phase 1
```

---

## Phase 3 — Async Click Tracking ✅

**Goal:** Mỗi redirect ghi lại 1 click mà không làm tăng latency.

### Done
- [x] `app/models/click.py` — SQLModel `table=True`: `url_id`, `clicked_at`, `ip_address`, `user_agent`, `referer`
- [x] Migration: `create clicks table`
- [x] `app/repositories/click_repo.py` — `ClickRepository.create()`
- [x] `app/services/analytics.py` — `record_click(url_id, ip, user_agent, referer)`
  - INSERT into clicks
  - UPDATE urls SET click_count = click_count + 1
- [x] `app/api/v1/redirect.py` — wire `BackgroundTasks.add_task(record_click, ...)`
- [x] Cache format: Redis JSON `{id, original_url}` để cache hit vẫn có `url_id`
- [x] Tests: redirect → 302, click row tồn tại trong DB, `click_count` tăng atomic

**Definition of Done:** ✅ Click xuất hiện trong `clicks` sau redirect; latency không tăng.

---

## Phase 4 — Rate Limiting ✅

**Goal:** Abuse prevention với proper response headers.

### Tasks
- [x] `app/middleware/rate_limit.py` — `slowapi` limiter với Redis storage
- [x] Apply limits: 10/min shorten, 60/min redirect (per IP)
- [x] `RateLimitExceeded` → 429 JSON + `Retry-After` header
- [x] Tests: N+1 request từ cùng IP → 429, check headers

### Decisions
- Storage: Redis via `settings.redis_url`
- Error format: custom JSON handler + `Retry-After`
- Scope: only `POST /api/v1/shorten` and `GET /{short_code}`; defer other `GET /api/v1/*`
- Route signature: add `request: Request` to `shorten_url` for `slowapi`
- Test isolation: `clean_redis` uses `r.flushdb()` to clear cache and rate-limit keys

**Definition of Done:** ✅ Request thứ 11 đến `POST /shorten` trong 1 phút → 429.

---

## Phase 5 — Custom Slug + Expiry

**Goal:** Users kiểm soát short code và đặt TTL.

### Tasks
- [ ] `ShortenRequest` — thêm optional `custom_slug` (regex `[a-zA-Z0-9_-]{3,50}`)
- [ ] `ShortenRequest` — thêm optional `expires_at` (phải là tương lai)
- [ ] `ShortenerService.shorten()` — handle custom slug + conflict → 409
- [ ] `ShortenerService.resolve()` — kiểm tra `expires_at` (đã có)
- [ ] `DELETE /api/v1/url/{short_code}` — soft delete + `cache.invalidate_url()`
- [ ] Tests: custom slug, conflict 409, expired 410, delete + cache cleared

**Definition of Done:** Tất cả acceptance criteria SPEC.md F5 + F6 pass.

---

## Phase 6 — Analytics Endpoint

**Goal:** Trả về aggregated click data cho một short URL.

### Tasks
- [ ] `app/schemas/analytics.py` — `AnalyticsResponse`, `DailyClick`
- [ ] `app/services/analytics.py` — `get_analytics(short_code)`
  - Total clicks từ `urls.click_count`
  - Clicks per day 30 ngày gần nhất (`GROUP BY DATE(clicked_at)`)
  - Top 10 referers, top 10 user agents
- [ ] `app/repositories/click_repo.py` — các aggregation queries
- [ ] `app/api/v1/analytics.py` — `GET /api/v1/analytics/{short_code}`
- [ ] Tests: insert known clicks, assert đúng aggregation

**Definition of Done:** Analytics endpoint trả đúng counts so với test data.

---

## Phase 7 — QR Code

**Goal:** Sinh PNG QR code cho bất kỳ short URL nào.

### Tasks
- [ ] `app/services/qr.py` — `generate_qr(url: str, size: int) -> bytes`
- [ ] `app/api/v1/qr.py` — `GET /api/v1/qr/{short_code}?size=300`
  - Lookup URL (same active/expiry check)
  - `StreamingResponse(bytes, media_type="image/png")`
- [ ] Validate `size`: 100–1000, default 300
- [ ] Tests: 200 + `Content-Type: image/png`, valid PNG bytes

**Definition of Done:** Browser load QR endpoint hiển thị QR scannable.

---

## Phase 8 — Hardening & Polish

**Goal:** Production-quality code, complete coverage.

### Tasks
- [ ] `docker-compose.test.yml` — isolated postgres/redis cho CI
- [ ] Integration test: full flow (shorten → redirect → analytics → QR → delete)
- [ ] `make check` clean (ruff lint + format)
- [ ] `README.md` — quick start, curl examples, screenshot `/docs`
- [ ] OpenAPI docs verified tại `/docs`

**Definition of Done:** `make test` green, `make up && make migrate` → tất cả features hoạt động.

---

## Phase Dependency

```
Phase 0 ✅ → Phase 1 ✅ → Phase 2 ✅ → Phase 3 ✅
                                        ↓
                                    Phase 4
                                    Phase 5
                                    Phase 6 (cần Phase 3)
                                    Phase 7 (độc lập)
                                        ↓
                                    Phase 8
```

---

## Testing Strategy

| Type | Tool | Scope |
|------|------|-------|
| Integration | pytest + httpx ASGI | Full HTTP → FastAPI → real DB + Redis |
| Unit | pytest | Services isolated (base62, cache TTL, QR bytes) |

**Rule:** DB và Redis không bao giờ mock. Dùng real containers.

---

## Key Metrics để Demo trong Portfolio

- Redirect p99 latency: cache hit vs miss (Redis logs)
- Rate limiting: `curl` loop → 429 với headers
- Analytics JSON response
- QR code trong browser
- OpenAPI docs tại `/docs`
