# AI Software Quality Platform

Production-ready enterprise monorepo for an AI-powered software quality analysis platform.

## Structure

```
backend/    FastAPI + SQLAlchemy + Alembic (Clean Architecture, DI, Repository Pattern)
frontend/   React + TypeScript + TailwindCSS + Vite
cli/        Typer + Rich command-line interface
engines/    Pluggable analysis engines (analysis, quality, security, performance)
plugins/    Plugin system (base contracts + registry)
workers/    Background workers / task queues
llm/        LLM providers, prompts, and chains
sdk/        Client SDKs (Python)
docker/     Dockerfiles per service
docs/       Architecture, API, and usage documentation
scripts/    Dev / ops / migration scripts
```

## Quick start

```bash
docker compose -f docker/docker-compose.yml up --build
```

See `docs/architecture/overview.md` for the full architectural blueprint.

## Principles

- Clean Architecture (Domain / Application / Infrastructure / Interface)
- SOLID
- Dependency Injection
- Repository Pattern
- 12-Factor configuration
- Type-safe end to end (Pydantic v2, TypeScript strict)
