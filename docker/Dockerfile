FROM python:3.12-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Install dependencies từ lockfile — reproducible build
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Add venv vào PATH để uvicorn có thể gọi trực tiếp
ENV PATH="/app/.venv/bin:$PATH"

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
