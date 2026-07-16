# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────────────────────
# CLI — `qp` command-line tool packaged as a container.
# Usage: docker run --rm -it -v $PWD:/work qp:latest analyze /work
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1001 qp \
    && useradd  --system --uid 1001 --gid qp --home /home/qp --create-home qp

WORKDIR /opt/qp
COPY cli /opt/qp/cli
COPY engines /opt/qp/engines
COPY plugins /opt/qp/plugins
COPY llm /opt/qp/llm

RUN pip install --upgrade pip && pip install -e /opt/qp/cli

USER qp
WORKDIR /work
ENTRYPOINT ["qp"]
CMD ["--help"]
