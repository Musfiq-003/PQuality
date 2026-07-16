#!/usr/bin/env bash
set -euo pipefail
(cd backend && ruff check . && mypy app)
(cd frontend && npm run lint)
