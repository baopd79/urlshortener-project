# URL Shortener — Claude Code Context

## Project

High-performance URL shortening service. Portfolio project demonstrating production-grade Python/FastAPI API design.

## Docs

- [`docs/SPEC.md`](docs/SPEC.md) — Feature requirements + acceptance criteria
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Tech stack decisions, DB schema, API spec, project structure
- [`docs/ROADMAP.md`](docs/ROADMAP.md) — Implementation phases + Definition of Done per phase

## Tech Stack

Python 3.12, FastAPI, SQLModel (SQLAlchemy 2.x async + Pydantic v2), PostgreSQL 16, Redis 7, Alembic, slowapi, qrcode+Pillow, Docker Compose, pytest + httpx + pytest-asyncio, ruff

## Current Phase

Phase 1 ✅ Core shorten + redirect. Phase 2 ✅ Cache layer. Phase 3 ✅ Async click tracking. Phase 4 ✅ Rate limiting. Phase 5 — Custom slug + expiry (next).

---

## Architecture

```
Route (thin) → Service (business logic) → Repository (DB only)
                    ↓ raises AppException
              FastAPI handler (single, in main.py)
```

### Layer rules
- **Repository** (`app/repositories/`): chỉ `session.exec()`, không có logic
- **Service** (`app/services/`): business logic, gọi repo, raise `AppException` subclass
- **Route** (`app/api/v1/`): nhận request, gọi service, trả response — không có try/except
- **main.py**: `lifespan`, routers, 1 dòng `add_exception_handler(AppException, ...)`

---

## Code Conventions

### Dependency Injection — dùng `Annotated`
```python
# app/core/deps.py — định nghĩa type alias một lần
DbSession = Annotated[AsyncSession, Depends(get_db)]
RedisDep  = Annotated[aioredis.Redis, Depends(get_redis)]

def get_url_repo(db: DbSession) -> URLRepository: ...
URLRepoDep = Annotated[URLRepository, Depends(get_url_repo)]

def get_shortener_service(repo: URLRepoDep, redis: RedisDep) -> ShortenerService: ...
ShortenerServiceDep = Annotated[ShortenerService, Depends(get_shortener_service)]

# Route — không viết = Depends(...) trực tiếp
async def shorten_url(body: ShortenRequest, service: ShortenerServiceDep) -> ShortenResponse:
```

### Exception — base class, single handler
```python
# app/core/exceptions.py
class AppException(Exception):  # noqa: N818
    code: str = "INTERNAL_ERROR"
    http_status: int = 500
    default_message: str = "An unexpected error occurred"

    def __init__(self, message: str | None = None, details: dict | None = None) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)

# Subclass — chỉ khai báo 3 class var, không override __init__
class URLNotFoundError(AppException):
    code = "URL_NOT_FOUND"
    http_status = 404
    default_message = "URL not found"

# Response format thống nhất
# {"error": "URL_NOT_FOUND", "detail": "URL not found", "details": {...}}

# main.py — 1 dòng, không đổi khi thêm exception mới
app.add_exception_handler(AppException, app_exception_handler)
```

### SQLModel — model vs schema tách biệt
```python
# app/models/url.py — DB table (table=True)
class URL(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    ...

# app/schemas/url.py — Input/Output (không có table=True)
class ShortenRequest(SQLModel):   # Input
    url: AnyHttpUrl

class ShortenResponse(SQLModel):  # Output
    short_code: str
    short_url: str
    ...
```

### Alembic — models trước, autogenerate sau
```
1. Viết/sửa model  →  2. alembic revision --autogenerate -m "..."  →  3. review  →  4. alembic upgrade head
```
Không bao giờ viết migration tay trước khi có model.

### Repository — flush(), không commit()
```python
# Repository: chỉ flush() — gửi SQL lên DB, lấy generated ID, chưa đóng transaction
async def create(self, url: URL) -> URL:
    self.session.add(url)
    await self.session.flush()    # KHÔNG commit()
    await self.session.refresh(url)
    return url

# Repository expose commit()/rollback() để service gọi
async def commit(self) -> None: await self.session.commit()
async def rollback(self) -> None: await self.session.rollback()

# Service: quyết định transaction boundary
url = await self.repo.create(URL(...))
await self.repo.commit()  # service commit sau khi tất cả operations hoàn tất

# Lý do: nếu service cần 2 repo operations atomic, commit() sớm trong repo phá vỡ atomicity
```

### Repository — dùng `session.exec()` của SQLModel
```python
result = await self.session.exec(select(URL).where(URL.short_code == code))
return result.first()
# Không dùng session.execute() + .scalar_one_or_none()
```

### Router separation
- `app/api/v1/` — routes dưới prefix `/api/v1`
- `redirect.py` — mount ở root (không prefix) vì `GET /{short_code}` phải ở root URL

---

## Key Conventions

- Async everywhere: SQLModel async session, async Redis client, async pytest
- No DB/Redis mocks in tests — use real containers
- BackgroundTasks for click tracking (not Celery in v1)
- Soft delete only (`is_active=False`), never hard delete URLs
- Always invalidate Redis cache on URL deactivation
- `_request` cho handler params không dùng (FastAPI yêu cầu signature)
