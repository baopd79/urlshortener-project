# URL Shortener — Claude Code Context

## Project

High-performance URL shortening service. Portfolio project demonstrating production-grade Python/FastAPI API design.

## Docs

- [`docs/SPEC.md`](docs/SPEC.md) — Feature requirements + acceptance criteria
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Tech stack decisions, DB schema, API spec, project structure
- [`docs/ROADMAP.md`](docs/ROADMAP.md) — Implementation phases + Definition of Done per phase

## Tech Stack

Python, FastAPI, SQLAlchemy 2.x (async), PostgreSQL 16, Redis 7, Alembic, slowapi, qrcode+Pillow, Docker Compose, pytest + httpx + pytest-asyncio, ruff

## Key Conventions

- Async everywhere: SQLAlchemy async engine, async Redis client, async pytest
- No DB/Redis mocks in tests — use real containers (docker-compose.test.yml)
- BackgroundTasks for click tracking (not Celery in v1)
- Soft delete only (is_active=false), never hard delete URLs
- Always invalidate Redis cache on URL deactivation

## Current Phase

Phase 0 — Bootstrap (not started)
