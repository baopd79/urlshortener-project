---
name: docker-notes-urlshortener
description: Summary of Docker, Docker Compose, and environment variable decisions for the URL Shortener project
metadata:
  type: notes
---

# Docker Notes
<!-- File này gom lại các ý chính : vai trò Dockerfile, docker-compose.yml, khi nào cần build lại, vì sao override DATABASE_URL/REDIS_URL, localhost khác gì postgres trong Docker, cập nhật DB qua localhost có ảnh hưởng container không, và lý do thêm .dockerignore. -->
## Dockerfile

`docker/Dockerfile` is the build recipe for the API image.

Main responsibilities:
- Use a Python 3.12 image with `uv`.
- Set `/app` as the working directory.
- Copy `pyproject.toml` and `uv.lock`.
- Install production dependencies with `uv sync --frozen --no-dev`.
- Add `/app/.venv/bin` to `PATH` so commands like `uvicorn` are available.
- Copy project source code into the image.
- Define the default command to run FastAPI with Uvicorn.

If the API runs inside Docker from local source code, this Dockerfile is still needed because `docker-compose.yml` builds the `api` service from it.

## docker-compose.yml

`docker-compose.yml` runs the local development stack:
- `api`: FastAPI app, built from `docker/Dockerfile`.
- `postgres`: PostgreSQL 16 database.
- `redis`: Redis 7 cache/service.

Useful command:

```bash
docker compose up -d
```

Use this after Docker image/config changes:

```bash
docker compose up -d --build
```

Do not use `docker compose down -v` unless intentionally resetting local database data, because it removes the `postgres_data` volume.

## Running API Inside vs Outside Docker

If API runs inside Docker:
- Keep `Dockerfile`.
- `api` connects to database by service name: `postgres`.
- `api` connects to Redis by service name: `redis`.

If API runs outside Docker:
- Dockerfile is not needed for local API execution.
- Docker Compose can still run only infrastructure:

```bash
docker compose up -d postgres redis
```

- Local API should connect through exposed localhost ports:

```env
DATABASE_URL=postgresql+asyncpg://urluser:urlpass@localhost:5432/urlshortener
REDIS_URL=redis://localhost:6379/0
```

## Why docker-compose.yml Overrides DATABASE_URL and REDIS_URL

The `.env` file can use `localhost` for running the API directly on the host machine.

But inside the `api` container, `localhost` means the API container itself, not the host machine and not the Postgres/Redis containers.

Therefore `docker-compose.yml` overrides:

```yaml
DATABASE_URL: postgresql+asyncpg://urluser:urlpass@postgres:5432/urlshortener
REDIS_URL: redis://redis:6379/0
```

This lets the API container connect to the `postgres` and `redis` services over Docker Compose's internal network.

If these overrides are removed while `.env` still uses `localhost`, the API container will likely fail to connect to PostgreSQL and Redis.

## Updating Database via localhost

Because `postgres` exposes:

```yaml
ports:
  - "5432:5432"
```

tools on the host machine can connect to:

```text
localhost:5432
```

This still points to the same PostgreSQL container used by the Dockerized API.

So updating the database through `localhost:5432` from a local tool such as DBeaver, TablePlus, psql, or local migrations updates the same database that the API sees through `postgres:5432`.

## .dockerignore

The project was missing `.dockerignore`, so one was added at the project root.

Purpose:
- Reduce Docker build context size.
- Avoid copying local-only files into the image.
- Prevent secrets such as `.env` from being included by `COPY . .`.

Important ignored files/directories:
- `.env`, `.env.*`
- `.venv`
- `.git`
- caches such as `.pytest_cache`, `.ruff_cache`, `__pycache__`
- local editor config such as `.vscode`, `.idea`
- docs/memory/test files not needed in production image

`.env.example` is intentionally kept as an exception.
