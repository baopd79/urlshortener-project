---
name: project-urlshortener
description: URL Shortener portfolio project — goals, tech decisions, and current phase
metadata:
  type: project
---

Building a URL Shortener as a portfolio/CV project with the following goals:
- Demonstrate production-grade API design with Python/FastAPI
- Features: base62 short ID, Redis redirect cache, rate limiting, async click tracking, analytics, custom slug + expiry, QR code generation

**Tech stack decided:** FastAPI, SQLAlchemy 2.x (async), PostgreSQL 16, Redis 7, Alembic, slowapi, qrcode+Pillow, Docker Compose, pytest + httpx + pytest-asyncio, ruff

**Key decisions:**
- BackgroundTasks (not Celery) for click tracking in v1 — simpler infra, upgrade path documented
- Redis for rate limiting (not in-process) — correct under multiple workers
- No DB/Redis mocks in tests — real containers via docker-compose.test.yml
- Soft delete only for URLs

**Documentation created (2026-05-12):**
- `docs/SPEC.md` — feature requirements + acceptance criteria (F1–F7)
- `docs/ARCHITECTURE.md` — system diagram, DB schema, API spec, project structure, env vars
- `docs/ROADMAP.md` — 8 phases (Phase 0 Bootstrap → Phase 8 Hardening)
- `CLAUDE.md` — Claude Code context file

**Current phase:** Phase 0 (Bootstrap) — not started yet

**Why:** Portfolio project for CV, solo dev SDLC approach.
**How to apply:** Prioritize portfolio-visible features (OpenAPI docs, QR, analytics endpoint), keep infra simple (no Celery, no auth UI in v1).
