# Architecture Overview

The platform follows **Clean Architecture** with strict layer boundaries.

```
┌─────────────────────────────────────────────────────────────┐
│  Interface Layer:  FastAPI routers, CLI (Typer), SDK        │
├─────────────────────────────────────────────────────────────┤
│  Application Layer: Services / Use Cases                     │
├─────────────────────────────────────────────────────────────┤
│  Domain Layer:      Entities, Value Objects, Interfaces      │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure:    SQLAlchemy, Redis, Qdrant, LLM providers │
└─────────────────────────────────────────────────────────────┘
```

## Principles

- **SOLID** across every layer.
- **Dependency Injection** via `dependency-injector`. The composition root
  is `app/core/container.py`; nothing else constructs infrastructure.
- **Repository Pattern**: domain talks to `IRepository`; SQLAlchemy details
  stay in `app/repositories/`.
- **Ports & Adapters**: infrastructure implements interfaces declared in
  `app/domain/interfaces/`.
- **Configuration** is centralized in `app/core/config.py` (Pydantic
  Settings, 12-factor).
- **Logging** is structured JSON via `structlog`.

## Services

- FastAPI backend (`backend/`)
- React + Vite + Tailwind frontend (`frontend/`)
- Typer + Rich CLI (`cli/`)
- Async workers (`workers/`) backed by Redis
- Pluggable analysis engines (`engines/`) discovered via `plugins/registry`
- LLM abstraction (`llm/providers`) with provider-agnostic interface
- Python SDK (`sdk/python`)

## Data Stores

- **PostgreSQL** – primary relational store, accessed via async SQLAlchemy
  + Alembic migrations.
- **Redis** – cache, rate-limiting, worker queues.
- **Qdrant** – vector store for embeddings.
