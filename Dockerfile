FROM python:3.12-slim

WORKDIR /service

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Install dependencies (layer cached unless pyproject.toml/uv.lock changes)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy application code (excludes .venv, .env via .dockerignore)
COPY . .

# Non-root user for security
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser:appuser /service
USER appuser

# Cloud Run injects PORT env var; default to 8000 for local dev
EXPOSE 8080

# Use the pre-built venv directly to avoid uv re-syncing at runtime
ENV PATH="/service/.venv/bin:$PATH"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
