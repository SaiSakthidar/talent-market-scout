# Backend: FastAPI + LangGraph agent. Build context is the repo root (see docker-compose.yml).
FROM python:3.12-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src ./src
COPY samples /app/samples
RUN uv sync --frozen --no-dev
ENV PATH="/app/backend/.venv/bin:$PATH" SAMPLES_DIR=/app/samples
RUN useradd --create-home app && mkdir -p /app/backend/.cache /app/data/recordings && chown -R app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')" || exit 1
# One worker on purpose: the checkpointer and Store are in memory (a paused run must hit the same process).
CMD ["uvicorn", "scout.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
