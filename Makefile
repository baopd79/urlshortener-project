PYTHON  := .venv/bin/python
PYTEST  := .venv/bin/pytest
RUFF    := .venv/bin/ruff

.DEFAULT_GOAL := help
.PHONY: help install \
        up down build logs shell \
        migrate migration downgrade \
        test test-v test-cov \
        lint format check \
        psql redis-cli \
        clean

# ── Help ────────────────────────────────────────────────────────────────────────

help: ## Hiển thị danh sách lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ── Setup ───────────────────────────────────────────────────────────────────────

install: ## Tạo .venv + cài tất cả deps
	python3.12 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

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

redis-cli: ## Kết nối Redis CLI
	docker compose exec redis redis-cli

# ── Tests ───────────────────────────────────────────────────────────────────────

test: ## Chạy tất cả tests (cần Docker postgres + redis)
	$(PYTEST) tests/ -q

test-v: ## Chạy tests với output chi tiết
	$(PYTEST) tests/ -v

test-cov: ## Chạy tests + coverage report
	$(PYTEST) tests/ --cov=app --cov-report=term-missing -q

# ── Code quality ────────────────────────────────────────────────────────────────

lint: ## Kiểm tra lỗi với ruff
	$(RUFF) check .

format: ## Format code với ruff
	$(RUFF) format .

check: ## Lint + format check không sửa file (dùng trong CI)
	$(RUFF) check . && $(RUFF) format --check .

# ── Cleanup ─────────────────────────────────────────────────────────────────────

clean: ## Xóa cache files
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache"   -exec rm -rf {} + 2>/dev/null || true
