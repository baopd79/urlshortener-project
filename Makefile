.DEFAULT_GOAL := help
.PHONY: help install \
        up down build logs shell \
        migrate migration downgrade \
        test test-v test-cov test-db-create \
        lint format check \
        psql psql-local redis-cli redis-flush redis-keys \
        clean kills

# ── Help ────────────────────────────────────────────────────────────────────────

help: ## Hiển thị danh sách lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ── Setup ───────────────────────────────────────────────────────────────────────

install: ## Tạo .venv + cài tất cả deps (uv)
	uv sync --group dev

# ── Docker ──────────────────────────────────────────────────────────────────────

up: ## Khởi động tất cả services (api + postgres + redis)
	docker compose up -d

down: ## Dừng tất cả services
	docker compose down

build: ## Build lại Docker image api
	docker compose build api

logs: ## Xem logs realtime của api
	docker compose logs -f api

shell: ## Vào bash trong container api
	docker compose exec api bash

# ── Database ────────────────────────────────────────────────────────────────────

migrate: ## Chạy tất cả migrations (alembic upgrade head)
	docker compose exec api alembic upgrade head

migration: ## Sinh migration từ model: make migration msg="create clicks table"
	@test -n "$(msg)" || (echo "❌  Thiếu msg. Dùng: make migration msg=\"your message\"" && exit 1)
	docker compose exec api alembic revision --autogenerate -m "$(msg)"

downgrade: ## Rollback 1 migration
	docker compose exec api alembic downgrade -1

psql: ## Kết nối PostgreSQL
	docker compose exec postgres psql -U urluser -d urlshortener
psql-local: ## Kết nối PostgreSQL local (localhost:5432)
	psql -h localhost -p 5432 -U urluser -d urlshortener

redis-cli: ## Kết nối Redis CLI tương tác
	docker compose exec redis redis-cli

redis-flush: ## Xóa toàn bộ cache Redis (FLUSHALL)
	docker compose exec redis redis-cli FLUSHALL

redis-keys: ## Liệt kê tất cả keys trong Redis
	docker compose exec redis redis-cli KEYS '*'

# ── Tests ───────────────────────────────────────────────────────────────────────

test-db-create: ## Tạo urlshortener_test database (chạy 1 lần sau khi clone)
	docker compose exec postgres psql -U urluser -d postgres \
		-c "SELECT 1 FROM pg_database WHERE datname='urlshortener_test'" \
		| grep -q 1 || docker compose exec postgres psql -U urluser -d postgres \
		-c "CREATE DATABASE urlshortener_test;"
test-db-drop: ## Xóa urlshortener_test database
	docker compose exec postgres psql -U urluser -d postgres \
		-c "DROP DATABASE IF EXISTS urlshortener_test;"
test: ## Chạy tất cả tests (cần Docker postgres + redis)
	uv run pytest tests/ -q

test-v: ## Chạy tests với output chi tiết
	uv run pytest tests/ -v

test-cov: ## Chạy tests + coverage report
	uv run pytest tests/ --cov=app --cov-report=term-missing -q

# ── Code quality ────────────────────────────────────────────────────────────────

lint: ## Kiểm tra lỗi với ruff
	uv run ruff check .

format: ## Format code với ruff
	uv run ruff format .

check: ## Lint + format check không sửa file (dùng trong CI)
	uv run ruff check . && uv run ruff format --check .

# ── Cleanup ─────────────────────────────────────────────────────────────────────

clean: ## Xóa cache files
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache"   -exec rm -rf {} + 2>/dev/null || true

kills: ## Dừng process đang chiếm cổng 8000 (nếu có)
	lsof -i :8000

# curl -v http://localhost:8000/shortener
# curl -L http://localhost:8000/shortener
# curl -I http://localhost:8000/shortener