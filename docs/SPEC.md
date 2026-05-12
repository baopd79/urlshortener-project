# URL Shortener — Product Specification

## 1. Overview

High-performance URL shortening service with rate limiting, Redis caching, and async click analytics. Built as a portfolio project demonstrating production-grade API design with Python/FastAPI.

**Tagline:** "Rút gọn URL tốc độ cao với giới hạn tốc độ, bộ nhớ đệm và phân tích nhấp chuột bất đồng bộ."

---

## 2. User Stories & Acceptance Criteria

### F1 — Shorten URL (base62)

| Story | Acceptance Criteria |
|-------|---------------------|
| As an API user, I want to shorten a long URL | POST `/api/v1/shorten` returns `short_code` + full short URL |
| | Short code is 7 chars, base62 `[0-9a-zA-Z]` |
| | Duplicate original URLs return the existing short code |
| | Invalid URLs (no scheme, malformed) return 422 |

### F2 — Redirect with Cache

| Story | Acceptance Criteria |
|-------|---------------------|
| As a visitor, I want `GET /{short_code}` to redirect me to the original URL | Returns HTTP 302 |
| | First lookup: read from PostgreSQL, write to Redis (TTL = remaining URL lifetime or 24h) |
| | Subsequent lookups: read from Redis only (< 5ms target) |
| | Expired or inactive URLs return 410 Gone |
| | Unknown short code returns 404 |

### F3 — Rate Limiting

| Story | Acceptance Criteria |
|-------|---------------------|
| As an operator, I want to prevent abuse | Anonymous: 10 shorten requests / minute / IP |
| | Anonymous: 60 redirect requests / minute / IP |
| | API key holders: 100 shorten / minute |
| | Rate limit headers returned: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` |
| | Exceeded: HTTP 429 with `Retry-After` header |

### F4 — Async Click Tracking

| Story | Acceptance Criteria |
|-------|---------------------|
| As an owner, I want each redirect to record a click | Click recorded without blocking the redirect response |
| | Captured fields: `url_id`, `clicked_at`, `ip_address`, `user_agent`, `referer` |
| | Uses FastAPI `BackgroundTask` — redirect completes first, tracking second |
| | Failures in tracking do NOT affect redirect latency or correctness |

### F5 — Analytics Dashboard (API)

| Story | Acceptance Criteria |
|-------|---------------------|
| As an owner, I want click analytics for my URL | `GET /api/v1/analytics/{short_code}` returns JSON |
| | Response includes: total clicks, clicks by day (last 30 days), top referers, top user agents |
| | Data aggregated from `clicks` table |

### F6 — Custom Slug + Expiry

| Story | Acceptance Criteria |
|-------|---------------------|
| As a user, I want to choose my own short code | Optional `custom_slug` field in shorten request |
| | Custom slug: 3–50 chars, `[a-zA-Z0-9_-]` only |
| | Conflict with existing slug → 409 Conflict |
| | Optional `expires_at` (ISO8601 datetime) in shorten request |
| | Expired URL redirects return 410 Gone |

### F7 — QR Code Generation

| Story | Acceptance Criteria |
|-------|---------------------|
| As a user, I want a QR code for my short URL | `GET /api/v1/qr/{short_code}` returns PNG image |
| | QR encodes the full short URL (e.g., `https://sho.rt/abc1234`) |
| | Unknown or expired codes return 404 / 410 |
| | Optional `?size=` query param (default 300px, max 1000px) |

---

## 3. Non-Functional Requirements

| Category | Target |
|----------|--------|
| Redirect latency (cache hit) | < 10ms p99 |
| Redirect latency (cache miss) | < 50ms p99 |
| Shorten latency | < 100ms p99 |
| Short code collision | Base62, 7 chars → ~3.5T space; retry on collision |
| Uptime | Best-effort (portfolio project) |
| Security | No auth required for basic use; API key optional for higher rate limit |

---

## 4. Out of Scope (v1)

- User accounts / JWT auth UI
- Custom domains
- Link preview / safe-browse check
- Geolocation analytics (IP → country)
- Click-through rate goals / A-B testing
- Admin panel frontend (API-only)
