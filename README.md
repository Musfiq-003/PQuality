# PQuality — AI Software Quality Platform
### Project Overview & Architecture Breakdown

---

## What Is It?

**PQuality** is a production-ready, enterprise-grade **AI-powered software quality analysis platform** structured as a full-stack monorepo. It combines static analysis, AI-driven code review, security scanning, performance profiling, test generation, and an interactive LLM assistant — all orchestrated through a Clean Architecture backend and a modern React frontend.

---

## Guiding Principles

| Principle | Detail |
|---|---|
| **Clean Architecture** | Domain / Application / Infrastructure / Interface layering |
| **SOLID** | Single Responsibility, Open/Closed, Liskov, Interface Segregation, Dependency Inversion |
| **Dependency Injection** | DI container (`app/core/container.py`) wires services at startup |
| **Repository Pattern** | Data access isolated behind repository interfaces |
| **12-Factor Config** | Environment-driven configuration via Pydantic v2 Settings |
| **Type Safety** | Pydantic v2 on the backend, TypeScript strict mode on the frontend |

---

## Top-Level Directory Map

```
PQuality/
├── backend/        FastAPI + SQLAlchemy + Alembic (Python)
├── frontend/       Standalone React + Vite (legacy/alt UI)
├── src/            TanStack Start + Radix UI (primary full-stack UI)
├── engines/        Pluggable analysis engines
├── agents/         LLM-powered specialist agents
├── llm/            LLM gateway, providers, prompts, chains
├── workers/        Background task queue workers
├── plugins/        Plugin system (discovery, registry, lifecycle)
├── sdk/            Python client SDK
├── cli/            Typer + Rich CLI tool
├── docker/         Per-service Dockerfiles + Compose files
├── docs/           Architecture, API, and guides documentation
└── scripts/        Dev / ops / migration helper scripts
```

---

## Component Breakdown

---

### 🐍 `backend/` — FastAPI Application Server

The Python API server following Clean Architecture with 4 distinct layers.

```
backend/app/
├── main.py              Application factory (create_app)
├── api/v1/endpoints/
│   ├── assistant.py     Chat/streaming endpoints
│   ├── jobs.py          Analysis job lifecycle CRUD
│   ├── stats.py         Quality metrics & statistics
│   ├── workflows.py     Multi-step workflow triggers
│   ├── health.py        Health check
│   └── ws.py            WebSocket real-time updates
├── core/
│   ├── config.py        Pydantic Settings (env-driven)
│   ├── container.py     Dependency Injection container
│   ├── middleware.py     AccessLog + RequestContext middleware
│   └── error_handlers.py  Global exception → HTTP response mapping
├── domain/
│   ├── entities/        Pure business objects (no DB dependency)
│   └── interfaces/      Abstract repository + service contracts
├── infrastructure/      SQLAlchemy ORM models, DB session, external adapters
├── services/
│   ├── assistant.py     AI assistant orchestration
│   ├── engine_adapters.py  Bridge between API and analysis engines
│   ├── job_runner.py    Job lifecycle management
│   └── job_queue.py     In-process task queuing
├── repositories/        Concrete repository implementations
├── schemas/             Pydantic I/O schemas (request/response)
├── models/              SQLAlchemy table models
└── dependencies/        FastAPI Depends() providers
```

**Middleware stack** (outermost → innermost):
`CORS → RequestContext → AccessLog → GZip → Route Handler`

**Database**: PostgreSQL via SQLAlchemy async. Migrations via Alembic.

---

### ⚛️ `src/` — Primary Full-Stack UI (TanStack Start)

The main application UI, built with TanStack Router + React 19 + Radix UI + Tailwind v4.

```
src/
├── routes/
│   ├── index.tsx         Dashboard / home
│   ├── projects.tsx      Project management
│   ├── chat.tsx          AI assistant chat
│   ├── chat.$threadId.tsx  Threaded conversation
│   ├── files.tsx         File browser / explorer
│   ├── tests.tsx         Test suite viewer
│   ├── coverage.tsx      Code coverage dashboard
│   ├── security.tsx      Security findings
│   ├── performance.tsx   Performance metrics
│   ├── dependencies.tsx  Dependency graph
│   ├── reports.tsx       Generated reports
│   ├── plugins.tsx       Plugin management UI
│   └── settings.tsx      App settings
├── components/
│   ├── app-sidebar.tsx   Navigation sidebar
│   ├── new-project-panel.tsx  Project creation wizard
│   ├── stat-card.tsx     Reusable metric card
│   ├── chat/             Chat UI sub-components
│   └── ui/               Radix-based design system components
├── hooks/                Custom React hooks
├── lib/                  Utilities, API client helpers
├── server.ts             Nitro server entry (SSR/API)
└── router.tsx            TanStack router definition
```

**Key frontend dependencies:**
- `@tanstack/react-router` + `@tanstack/react-start` — file-based routing + SSR
- `@ai-sdk/react` + `ai` — streaming AI chat integration
- `recharts` — metrics and chart visualizations
- `react-syntax-highlighter` + `react-markdown` — code display
- `@radix-ui/*` — 20+ headless accessible components
- `zod` + `react-hook-form` — type-safe form validation
- `sonner` — toast notifications

---

### ⚙️ `engines/` — Pluggable Analysis Engines

The core compute layer — each sub-engine is independent and focused.

```
engines/
├── analysis/        General code analysis orchestration
├── ast_parser/      AST parsing (language-agnostic tree extraction)
├── dep_graph/       Dependency graph builder
├── mutation/        Mutation testing engine
├── orchestrator/    Multi-engine job orchestration
├── performance/     Performance profiling engine
├── quality/         Code quality scoring
├── rag/             Retrieval-Augmented Generation (code context)
├── report/          Report generation engine
├── scanner/         File scanner / code ingestion
├── security/        Security vulnerability scanning
├── static_analysis/ Static analysis rules engine
└── testing/         Test generation + analysis engine
```

> The `engine_adapters.py` service in the backend bridges API requests → engine calls with uniform contracts.

---

### 🤖 `agents/` — LLM Specialist Agents

AI agents organized by domain, each wrapping an LLM with specialized prompts and tools.

```
agents/
├── documentation/   Auto-doc generation agent
├── framework/       Framework-specific guidance agent
├── performance/     Performance analysis agent
├── project/         Project-level intelligence agent
├── report/          Report drafting agent
├── review/          Code review agent
├── security/        Security audit agent
└── testing/         Test generation agent
```

---

### 🧠 `llm/` — LLM Gateway & Provider Abstraction

Unified LLM layer that abstracts away specific provider details.

```
llm/
├── gateway.py       Central routing gateway (provider selection logic)
├── router/          Smart routing (cost/latency/capability based)
├── providers/
│   ├── base.py      Abstract provider interface
│   ├── litellm.py   LiteLLM multi-model provider
│   ├── openrouter.py  OpenRouter aggregator
│   ├── ollama.py    Local Ollama provider
│   └── huggingface.py  HuggingFace Inference API
├── prompts/         Prompt templates per domain
├── chains/          Multi-step LLM chains
├── cost.py          Token cost tracking
├── retry.py         Retry logic with backoff
├── logging.py       LLM call structured logging
└── types.py         Shared type definitions
```

---

### 🔄 `workers/` — Background Task Workers

Async background processing for long-running analysis jobs.

```
workers/
├── worker.py        Worker entrypoint + event loop
├── tasks/
│   └── analysis.py  Analysis job task handler
└── queues/          Queue configuration (Redis-backed)
```

---

### 🔌 `plugins/` — Plugin System

A full plugin lifecycle system for extending platform capabilities.

```
plugins/
├── base/            Abstract plugin contracts / interfaces
├── registry/        Plugin registry (v1)
├── registry_v2.py   Updated registry with versioning
├── manager.py       Plugin lifecycle (load, enable, disable, unload)
├── loader.py        Dynamic module loading
├── discovery.py     Auto-discovery of installed plugins
├── manifest.py      Plugin manifest schema
├── api.py           REST API surface for plugins
└── python/          Python-native plugin runtime
```

---

### 📦 `sdk/python/` — Python Client SDK

A client library for external consumers of the platform API, enabling programmatic access.

---

### 🖥️ `cli/` — Command-Line Interface

Built with **Typer + Rich** for a polished terminal UX. Provides developer-facing commands for running analyses, managing projects, and interacting with the backend.

---

### 🐳 `docker/` — Container Orchestration

```
docker/
├── docker-compose.yml          Dev compose (all services)
├── docker-compose.prod.yml     Production compose
├── backend/                    Backend Dockerfile
├── frontend/                   Frontend Dockerfile
├── worker/                     Worker Dockerfile
├── nginx/                      Reverse proxy config
├── postgres/                   DB init scripts
├── qdrant/                     Vector DB config (for RAG)
└── redis/                      Queue broker config
```

**Infrastructure services**: PostgreSQL · Redis · Qdrant (vector DB) · Nginx

---

## Data Flow: Analysis Job Lifecycle

```mermaid
sequenceDiagram
    participant UI as Frontend (TanStack)
    participant API as FastAPI /api/v1
    participant SVC as JobRunner Service
    participant ENG as Engine (e.g. security)
    participant LLM as LLM Gateway
    participant WRK as Worker (Redis Queue)
    participant WS  as WebSocket

    UI->>API: POST /jobs {project_id, type}
    API->>SVC: create_job()
    SVC->>WRK: enqueue(analysis_task)
    WRK->>ENG: run_analysis()
    ENG->>LLM: enrich_findings()
    LLM-->>ENG: AI insights
    ENG-->>WRK: results
    WRK-->>SVC: update job status
    SVC-->>WS: push status event
    WS-->>UI: real-time update
    UI->>API: GET /stats → display results
```

---

## Tech Stack Summary

| Layer | Technology |
|---|---|
| **Primary UI** | React 19, TanStack Router/Start, Radix UI, Tailwind v4 |
| **Alt UI** | React + Vite (standalone `frontend/`) |
| **Backend** | FastAPI, SQLAlchemy (async), Pydantic v2 |
| **DB** | PostgreSQL + Alembic migrations |
| **Queue** | Redis (task broker) |
| **Vector DB** | Qdrant (RAG engine) |
| **LLM** | LiteLLM, OpenRouter, Ollama, HuggingFace |
| **Workers** | Custom async workers (Python) |
| **CLI** | Typer + Rich |
| **Infra** | Docker Compose (dev + prod), Nginx reverse proxy |
| **Package Manager** | Bun (JS), pyproject.toml (Python) |

---

## Key Entry Points

| Purpose | File |
|---|---|
| Start backend | `backend/app/main.py` → `create_app()` |
| Start full-stack UI | `src/start.ts` (Nitro/TanStack) |
| Start worker | `workers/worker.py` |
| Docker everything | `docker/docker-compose.yml` |
| Architecture docs | `docs/architecture/overview.md` |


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
- Type-safe end to end ( Pydantic v2, TypeScript strict )
