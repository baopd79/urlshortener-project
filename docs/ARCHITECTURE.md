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
| ORM | **SQLAlchemy 2.x** (async) | Mature, async support, works well with Alembic |
| Migrations | **Alembic** | Schema versioning, required for any real project |
| Primary DB | **PostgreSQL 16** | ACID, `INET` type for IPs, good JSON support for analytics |
| Cache / Rate limit store | **Redis 7** | Sub-ms reads, atomic INCR for rate limiting, TTL support |
| Rate limiting | **slowapi** | FastAPI-native wrapper around `limits` library |
| QR code | **qrcode + Pillow** | De-facto standard for Python QR generation |
| Async task | **FastAPI BackgroundTasks** | No extra broker needed for single-instance; upgrade to Celery if scaling |
| Containerization | **Docker + Compose** | Reproducible dev environment, portfolio-friendly |
| Testing | **pytest + httpx + pytest-asyncio** | Full async test support, ASGI transport |
| Linting | **ruff** | Fast, replaces flake8 + isort + pyupgrade |
| Type checking | **mypy** (optional) | Good signal for portfolio quality |

### Decision: BackgroundTasks vs Celery

**Chose BackgroundTasks** for v1 because:
- Zero extra infrastructure (no broker, no worker process)
- Sufficient for single-instance deployment
- Keeps Docker Compose simple

**Upgrade path:** If click volume requires worker isolation, swap to Celery + Redis as broker. The `analytics_service.record_click()` interface stays the same.

### Decision: Redis for Rate Limiting (not in-memory)

**Chose Redis** over in-process counters because:
- Works correctly across multiple FastAPI workers (Gunicorn/Uvicorn)
- Uses the same Redis instance already needed for URL cache
- `slowapi` supports Redis storage out of the box

---

## 3. Database Schema

```sql
-- API key holders (optional, enables higher rate limits)
CREATE TABLE users (
    id          SERIAL PRIMARY KEY,
    api_key     VARCHAR(64) UNIQUE NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    tier        VARCHAR(20) DEFAULT 'free'   -- 'free' | 'pro'
);

-- Core URL table
CREATE TABLE urls (
    id           SERIAL PRIMARY KEY,
    short_code   VARCHAR(50) UNIQUE NOT NULL,   -- base62 7-char or custom slug
    original_url TEXT NOT NULL,
    is_custom    BOOLEAN DEFAULT FALSE,
    is_active    BOOLEAN DEFAULT TRUE,
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    expires_at   TIMESTAMPTZ,                   -- NULL = never expires
    user_id      INTEGER REFERENCES users(id),
    click_count  BIGINT DEFAULT 0               -- denormalized fast counter
);

CREATE INDEX idx_urls_short_code ON urls(short_code);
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

---

## 4. API Specification

### Base URL: `/api/v1`

#### POST `/api/v1/shorten`
```json
// Request
{
  "url": "https://example.com/very/long/path",
  "custom_slug": "my-link",        // optional, 3-50 chars [a-zA-Z0-9_-]
  "expires_at": "2026-12-31T23:59:59Z"  // optional ISO8601
}

// Response 201
{
  "short_code": "my-link",
  "short_url": "http://localhost:8000/my-link",
  "original_url": "https://example.com/very/long/path",
  "expires_at": "2026-12-31T23:59:59Z",
  "created_at": "2026-05-12T10:00:00Z"
}
```

#### GET `/{short_code}`
- `302` → redirect to original URL (Redis cache → PostgreSQL fallback)
- `404` → unknown code
- `410` → expired or deactivated

#### GET `/api/v1/analytics/{short_code}`
```json
// Response 200
{
  "short_code": "my-link",
  "original_url": "https://example.com/...",
  "total_clicks": 1523,
  "clicks_last_30_days": [
    {"date": "2026-05-12", "count": 42},
    ...
  ],
  "top_referers": [
    {"referer": "https://twitter.com", "count": 300},
    ...
  ],
  "top_user_agents": [
    {"user_agent": "Mozilla/5.0...", "count": 800}
  ]
}
```

#### GET `/api/v1/qr/{short_code}?size=300`
- `200` → `Content-Type: image/png`
- `404` / `410` for unknown/expired

#### DELETE `/api/v1/url/{short_code}`
- `204` → deactivated (soft delete: `is_active = false`)
- `404` → not found

---

## 5. Caching Strategy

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
       │    ├── NOT FOUND / EXPIRED → return 404/410 (do NOT cache negatives long)
       │    │
       │    └── FOUND → Redis SET key="url:{short_code}" value=original_url
       │               TTL = min(24h, seconds_until_expiry)
       │
       ▼
  BackgroundTask: record_click(url_id, request metadata)
       │
       ▼
  Return 302 redirect (immediate, before task runs)
```

**Cache invalidation:** On soft-delete (`is_active=false`), `DEL url:{short_code}` from Redis immediately.

---

## 6. Rate Limiting Design

Using **slowapi** with Redis storage:

| Endpoint | Limit | Key |
|----------|-------|-----|
| `POST /api/v1/shorten` | 10/minute | IP |
| `GET /{short_code}` | 60/minute | IP |
| `GET /api/v1/*` | 30/minute | IP |

Headers returned on every response:
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`  
- `X-RateLimit-Reset` (Unix timestamp)

---

## 7. Project Structure

```
urlshortener-project/
├── app/
│   ├── main.py                  # FastAPI app factory, lifespan, middleware
│   ├── api/
│   │   └── v1/
│   │       ├── router.py        # include all sub-routers
│   │       ├── shorten.py       # POST /shorten, DELETE /url/{code}
│   │       ├── redirect.py      # GET /{short_code}
│   │       ├── analytics.py     # GET /analytics/{code}
│   │       └── qr.py            # GET /qr/{code}
│   ├── core/
│   │   ├── config.py            # pydantic-settings, env vars
│   │   ├── database.py          # async SQLAlchemy engine + session factory
│   │   └── redis.py             # Redis client singleton
│   ├── models/
│   │   ├── url.py               # SQLAlchemy URL model
│   │   └── click.py             # SQLAlchemy Click model
│   ├── schemas/
│   │   ├── url.py               # Pydantic request/response schemas
│   │   └── analytics.py         # Pydantic analytics response
│   ├── services/
│   │   ├── shortener.py         # base62 encode, URL creation logic
│   │   ├── cache.py             # Redis get/set/delete wrappers
│   │   ├── analytics.py         # click recording + aggregation queries
│   │   └── qr.py               # QR code generation
│   └── middleware/
│       └── rate_limit.py        # slowapi limiter setup
├── migrations/
│   ├── env.py
│   └── versions/
├── tests/
│   ├── conftest.py              # async test client, test DB setup
│   ├── test_shorten.py
│   ├── test_redirect.py
│   ├── test_analytics.py
│   ├── test_rate_limit.py
│   └── test_qr.py
├── docs/
│   ├── SPEC.md
│   ├── ARCHITECTURE.md
│   └── ROADMAP.md
├── docker/
│   ├── Dockerfile
│   └── nginx.conf               # optional reverse proxy
├── docker-compose.yml
├── docker-compose.test.yml      # isolated test DB + Redis
├── pyproject.toml               # deps + ruff + mypy config
├── alembic.ini
├── .env.example
└── CLAUDE.md
```

---

## 8. Environment Variables

```env
# .env.example
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/urlshortener
REDIS_URL=redis://localhost:6379/0
BASE_URL=http://localhost:8000        # used to construct short URLs
SECRET_KEY=change-me-in-production

# Optional
LOG_LEVEL=INFO
ALLOWED_HOSTS=*
```
