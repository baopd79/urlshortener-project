FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

# Install dependencies từ lockfile — reproducible build
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Add venv vào PATH để uvicorn có thể gọi trực tiếp
ENV PATH="/app/.venv/bin:$PATH"

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
