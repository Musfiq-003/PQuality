#!/usr/bin/env bash
set -euo pipefail

# One-shot local bootstrap.
cp -n .env.example .env || true

echo "==> Installing backend deps"
(cd backend && python -m pip install -e '.[dev]')

echo "==> Installing CLI"
(cd cli && python -m pip install -e .)

echo "==> Installing frontend deps"
(cd frontend && npm install)

echo "Done. Run: docker compose -f docker/docker-compose.yml up --build"
