# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────────────────────
# Worker — background task runner (shares backend deps, different entrypoint)
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/backend:/app \
    APP_ENV=production \
    WORKER_CONCURRENCY=4

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev libpq5 tini \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1001 app \
    && useradd  --system --uid 1001 --gid app --home /app app

WORKDIR /app

COPY backend/pyproject.toml /app/backend/pyproject.toml
RUN pip install --upgrade pip && pip install -e /app/backend

COPY --chown=app:app backend  /app/backend
COPY --chown=app:app engines  /app/engines
COPY --chown=app:app plugins  /app/plugins
COPY --chown=app:app llm      /app/llm
COPY --chown=app:app workers  /app/workers
COPY --chown=app:app agents   /app/agents

USER app

# Simple liveness: worker process file marker
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD pgrep -f "workers.worker" > /dev/null || exit 1

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "-m", "workers.worker"]
