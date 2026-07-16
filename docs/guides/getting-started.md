# Getting Started

## Requirements

- Docker + Docker Compose
- Python 3.11+ (local dev)
- Node.js 20+ (local dev)

## Bootstrap

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yml up --build
```

Services:

- Backend: http://localhost:8000/docs
- Frontend: http://localhost:3000
- Postgres: localhost:5432
- Redis: localhost:6379
- Qdrant: localhost:6333

## Local development

```bash
# Backend
cd backend && pip install -e '.[dev]' && uvicorn app.main:app --reload

# Frontend
cd frontend && npm install && npm run dev

# CLI
cd cli && pip install -e . && qp --help
```

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "init"
alembic upgrade head
```
