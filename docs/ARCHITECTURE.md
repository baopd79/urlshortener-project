# URL Shortener — Architecture & Design Decisions

## 1. System Diagram

```
                        ┌─────────────────────────────────────┐
                        │            Docker Network            │
                        │                                      │
  HTTP Request          │  ┌──────────┐      ┌─────────────┐  │
 ──────────────────────►│  │  FastAPI │─────►│    Redis    │  │
                        │  │  :8000   │      │  :6379      │  │
  HTTP Response         │  └────┬─────┘      └─────────────┘  │
 ◄──────────────────────│       │                              │
                        │       ▼ (cache miss / write)        │
                        │  ┌──────────────┐                   │
                        │  │  PostgreSQL  │                   │
                        │  │  :5432       │                   │
                        │  └──────────────┘                   │
                        └─────────────────────────────────────┘

  Click event (non-blocking)
  FastAPI BackgroundTask → INSERT into clicks table
```

---

## 2. Tech Stack & Rationale

| Layer | Choice | Why |
|-------|--------|-----|
| Framework | **FastAPI** | Async-native, auto OpenAPI docs, Pydantic validation |
| ORM | **SQLModel** (SQLAlchemy 2.x async + Pydantic v2) | Ít boilerplate hơn SQLAlchemy thuần, tích hợp Pydantic, dùng `session.exec()` |
| Migrations | **Alembic** | Schema versioning — model trước, autogenerate sau |
| Primary DB | **PostgreSQL 16** | ACID, `INET` type for IPs, good JSON support for analytics |
| Cache / Rate limit store | **Redis 7** | Sub-ms reads, atomic INCR for rate limiting, TTL support |
| Rate limiting | **slowapi** | FastAPI-native wrapper around `limits` library |
| QR code | **qrcode + Pillow** | De-facto standard for Python QR generation |
| Async task | **FastAPI BackgroundTasks** | No extra broker needed for single-instance; upgrade to Celery if scaling |
| Containerization | **Docker + Compose** | Reproducible dev environment, portfolio-friendly |
| Base image | **uv:python3.12-bookworm-slim** | Python + uv pre-installed, nhỏ hơn và nhất quán với toolchain |
| Package manager | **uv** | 10-100x nhanh hơn pip, lockfile (`uv.lock`) đảm bảo reproducible builds |
| Testing | **pytest + httpx + pytest-asyncio** | Full async test support, ASGI transport |
| Linting / Format | **ruff** | Fast, replaces flake8 + isort + pyupgrade |

### Decision: SQLModel thay vì SQLAlchemy thuần

**Chọn SQLModel** vì:
- Giảm boilerplate — không cần `Mapped[T]`, `mapped_column()` riêng lẻ
- `session.exec()` trả về typed result, không cần `.scalar_one_or_none()`
- Vẫn dùng SQLAlchemy engine + Alembic bên dưới — không mất tính năng nào

**Giữ schema tách biệt** (không dùng SQLModel làm cả model lẫn schema):
- `models/` — SQLModel với `table=True` (DB columns)
- `schemas/` — SQLModel không có `table=True` (API Input/Output)

### Decision: BackgroundTasks vs Celery

**Chọn BackgroundTasks** cho v1 vì:
- Zero extra infrastructure (no broker, no worker process)
- Sufficient cho single-instance deployment
- Giữ Docker Compose đơn giản

**Upgrade path:** Nếu click volume tăng, swap sang Celery + Redis broker. Interface `analytics_service.record_click()` không đổi.

### Decision: Redis cho Rate Limiting (không dùng in-memory)

**Chọn Redis** vì:
- Đúng khi chạy nhiều Uvicorn workers (in-memory counter sẽ sai)
- Dùng chung Redis instance đã có cho URL cache
- `slowapi` hỗ trợ Redis storage out of the box

---

## 3. Application Architecture

```
Route (thin) → Service (business logic) → Repository (DB only)
                    ↓ raises AppException
              FastAPI handler (1 dòng trong main.py)
```

### Layer Rules

| Layer | Trách nhiệm | Không được làm |
|-------|-------------|----------------|
| **Route** `app/api/v1/` | Nhận request, gọi service, trả response | try/except, business logic |
| **Service** `app/services/` | Business logic, gọi repo, raise AppException | Trực tiếp query DB |
| **Repository** `app/repositories/` | `session.exec()` — chỉ nói chuyện với DB | Business logic, commit() |

### Dependency Injection (Annotated)

```python
# app/core/deps.py — định nghĩa một lần, import vào route
DbSession           = Annotated[AsyncSession, Depends(get_db)]
RedisDep            = Annotated[aioredis.Redis, Depends(get_redis)]
URLRepoDep          = Annotated[URLRepository, Depends(get_url_repo)]
ShortenerServiceDep = Annotated[ShortenerService, Depends(get_shortener_service)]

def get_shortener_service(repo: URLRepoDep, redis: RedisDep) -> ShortenerService: ...

# Route — không viết = Depends(...) trực tiếp
async def shorten_url(body: ShortenRequest, service: ShortenerServiceDep) -> ShortenResponse:
```

### Exception Handling

```python
# AppException base class — subclass chỉ khai báo 3 class vars
class URLNotFoundError(AppException):
    code = "URL_NOT_FOUND"
    http_status = 404
    default_message = "URL not found"

# main.py — 1 dòng, không đổi khi thêm exception mới
app.add_exception_handler(AppException, app_exception_handler)

# Response format thống nhất
# {"error": "URL_NOT_FOUND", "detail": "URL not found", "details": {...}}
```

### Transaction Boundary

```python
# Repository: flush() — gửi SQL, lấy generated ID, chưa commit
async def create(self, url: URL) -> URL:
    self.session.add(url)
    await self.session.flush()
    await self.session.refresh(url)
    return url

# Repository: expose commit()/rollback() để service gọi
async def commit(self) -> None: await self.session.commit()

# Service: quyết định transaction boundary
url = await self.repo.create(URL(...))
await self.repo.commit()  # commit sau khi tất cả operations hoàn tất
```

### Router Order (quan trọng)

`GET /{short_code}` là catch-all — phải được include CUỐI CÙNG trong main.py.
Nếu include trước, các route cụ thể như `/health` sẽ bị nuốt bởi pattern `/{short_code}`.

```python
app.include_router(v1_router, prefix="/api/v1")  # specific routes trước
app.get("/health", ...)                           # specific routes trước
app.include_router(redirect_module.router)        # catch-all CUỐI CÙNG
```

---

## 4. Database Schema

```sql
-- Core URL table
CREATE TABLE urls (
    id           SERIAL PRIMARY KEY,
    short_code   VARCHAR(50) UNIQUE NOT NULL,   -- 7 ký tự random từ base62 alphabet (0-9a-zA-Z), hoặc custom slug
    original_url TEXT NOT NULL,
    is_custom    BOOLEAN DEFAULT FALSE,
    is_active    BOOLEAN DEFAULT TRUE,          -- soft delete only
    click_count  BIGINT DEFAULT 0,              -- denormalized fast counter
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    expires_at   TIMESTAMPTZ                    -- NULL = không hết hạn
);

-- short_code: UNIQUE CONSTRAINT tự tạo B-tree index — không cần index riêng
CREATE INDEX idx_urls_expires_at ON urls(expires_at) WHERE expires_at IS NOT NULL;

-- Click events (append-only, high write volume)
CREATE TABLE clicks (
    id          BIGSERIAL PRIMARY KEY,
    url_id      INTEGER NOT NULL REFERENCES urls(id),
    clicked_at  TIMESTAMPTZ DEFAULT NOW(),
    ip_address  INET,
    user_agent  TEXT,
    referer     TEXT
);

CREATE INDEX idx_clicks_url_id_date ON clicks(url_id, clicked_at DESC);
```

**Alembic flow:**
```
1. Viết/sửa SQLModel  →  2. alembic revision --autogenerate -m "..."
→  3. Review migration  →  4. alembic upgrade head
```
Không bao giờ viết migration trước khi có model.

---

## 5. API Specification

### Base URL: `/api/v1`

#### POST `/api/v1/shorten`
```json
// Request
{ "url": "https://example.com/very/long/path" }

// Response 201
{
  "short_code": "aB3xY7z",
  "short_url": "http://localhost:8000/aB3xY7z",
  "original_url": "https://example.com/very/long/path",
  "expires_at": null,
  "created_at": "2026-05-12T10:00:00Z"
}
```

#### GET `/{short_code}`
- `302` → redirect to original URL (Redis cache → PostgreSQL fallback)
- `404` → unknown code  `{"error": "URL_NOT_FOUND", "detail": "URL not found"}`
- `410` → expired or deactivated  `{"error": "URL_EXPIRED", "detail": "URL has expired"}`

#### GET `/api/v1/analytics/{short_code}`
```json
{
  "short_code": "aB3xY7z",
  "original_url": "https://example.com/...",
  "total_clicks": 1523,
  "clicks_last_30_days": [{"date": "2026-05-12", "count": 42}],
  "top_referers": [{"referer": "https://twitter.com", "count": 300}],
  "top_user_agents": [{"user_agent": "Mozilla/5.0...", "count": 800}]
}
```

#### GET `/api/v1/qr/{short_code}?size=300`
- `200` → `Content-Type: image/png`

#### DELETE `/api/v1/url/{short_code}`
- `204` → soft delete (`is_active = false`), xóa cache Redis

---

## 6. Caching Strategy

```
GET /{short_code}
       │
       ▼
  Redis GET key="url:{short_code}"
       │
   HIT ┤ MISS
       │    │
       │    ▼
       │  PostgreSQL SELECT WHERE short_code=? AND is_active=TRUE
       │    │
       │    ├── NOT FOUND / EXPIRED → raise URLNotFoundError / URLExpiredError
       │    │
       │    └── FOUND → Redis SET key TTL = min(24h, seconds_until_expiry)
       │
       ▼
  [Phase 3] BackgroundTask: record_click(url_id, request metadata)  ← non-blocking
       │
       ▼
  Return 302 redirect
```

**Cache invalidation:** Khi soft-delete, `DEL url:{short_code}` khỏi Redis ngay lập tức.

**Fail-open:** Redis errors không bao giờ fail redirect.
- `get_cached_url` → exception bắt, trả `None` (DB fallback)
- `cache_url` / `invalidate_url` → best-effort, exception bị bỏ qua (`pass`)

---

## 7. Rate Limiting Design

**slowapi** với Redis storage:

| Endpoint | Limit | Key |
|----------|-------|-----|
| `POST /api/v1/shorten` | 10/minute | IP |
| `GET /{short_code}` | 60/minute | IP |
| `GET /api/v1/*` | 30/minute | IP |

Headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`

---

## 8. Project Structure

```
urlshortener-project/
├── app/
│   ├── main.py                    # FastAPI app, lifespan, exception handler, routers
│   ├── api/
│   │   └── v1/
│   │       ├── router.py          # include sub-routers của /api/v1
│   │       ├── shorten.py         # POST /shorten
│   │       ├── redirect.py        # GET /{short_code} — mount ở root, không prefix
│   │       ├── analytics.py       # GET /analytics/{code}
│   │       └── qr.py              # GET /qr/{code}
│   ├── core/
│   │   ├── config.py              # pydantic-settings, đọc từ .env
│   │   ├── database.py            # async engine + SQLModel AsyncSession
│   │   ├── redis.py               # Redis client singleton
│   │   ├── deps.py                # Annotated DI: DbSession, URLRepoDep, ShortenerServiceDep
│   │   └── exceptions.py          # AppException base + subclasses + app_exception_handler
│   ├── models/
│   │   ├── __init__.py            # import all models (cho Alembic autogenerate)
│   │   └── url.py                 # SQLModel table=True
│   ├── schemas/
│   │   └── url.py                 # ShortenRequest (Input), ShortenResponse (Output)
│   ├── repositories/
│   │   └── url_repo.py            # URLRepository: flush(), commit(), exec() queries
│   ├── services/
│   │   ├── shortener.py           # ShortenerService: shorten(), resolve()
│   │   ├── cache.py               # Redis get/set/invalidate
│   │   ├── analytics.py           # record_click(), get_analytics()
│   │   └── qr.py                  # generate_qr()
│   └── middleware/
│       └── rate_limit.py          # slowapi limiter setup
├── migrations/
│   ├── env.py                     # SQLModel.metadata, async alembic
│   ├── script.py.mako
│   └── versions/
├── tests/
│   ├── conftest.py                # setup_db, clean_tables, async client fixture
│   ├── test_shorten.py
│   ├── test_redirect.py
│   ├── test_analytics.py
│   ├── test_rate_limit.py
│   └── test_qr.py
├── docs/
├── docker/
│   └── Dockerfile                 # FROM uv:python3.12-bookworm-slim
├── docker-compose.yml
├── Makefile                       # make up/down/migrate/test/lint/...
├── pyproject.toml                 # deps + [dependency-groups].dev + ruff + pytest config
├── uv.lock                        # lockfile — commit vào repo
├── alembic.ini
└── .env.example
```

---

## 9. Environment Variables

```env
# .env.example — copy thành .env và điều chỉnh

# Docker service names khi chạy trong compose
DATABASE_URL=postgresql+asyncpg://urluser:urlpass@postgres:5432/urlshortener
REDIS_URL=redis://redis:6379/0

# localhost khi chạy ngoài Docker
# DATABASE_URL=postgresql+asyncpg://urluser:urlpass@localhost:5432/urlshortener
# REDIS_URL=redis://localhost:6379/0

BASE_URL=http://localhost:8000
LOG_LEVEL=INFO
```
