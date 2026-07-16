# Docker Deployment

Each service in the platform is packaged as an independent, minimal image
that can be built, pushed, scaled, and deployed on its own — Compose is
provided for local orchestration, but nothing here is Compose-specific.

## Images

| Service    | Dockerfile                         | Base            | Runs as | Port |
| ---------- | ---------------------------------- | --------------- | ------- | ---- |
| `backend`  | `docker/backend/Dockerfile.prod`   | python:3.11-slim | non-root `app` (1001) | 8000 |
| `worker`   | `docker/worker/Dockerfile`         | python:3.11-slim | non-root `app` (1001) | –    |
| `frontend` | `docker/frontend/Dockerfile.prod`  | nginx:1.27-alpine | nginx   | 3000 |
| `cli`      | `docker/cli/Dockerfile`            | python:3.11-slim | non-root `qp` (1001) | –    |
| `gateway`  | `nginx:1.27-alpine` + `docker/nginx/nginx.conf` | – | nginx | 80 |

All application images use multi-stage builds, run as non-root, ship with
`tini` as PID 1, and declare Docker `HEALTHCHECK`s.

## Quick start (development)

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yml up --build
```

## Production stack

```bash
cp .env.production.example .env.production
$EDITOR .env.production                     # set POSTGRES_PASSWORD, APP_SECRET_KEY, LLM_API_KEY

docker compose -f docker/docker-compose.prod.yml --env-file .env.production build
docker compose -f docker/docker-compose.prod.yml --env-file .env.production up -d
```

The production stack exposes **only** the `gateway` (port 80). Backend,
frontend, Postgres, Redis, and Qdrant sit on private networks (`internal`,
`edge`) and are unreachable from the host.

### Independent deployment

Because each service is its own image, you can build and ship them
separately — no service depends on another's build context.

```bash
# Build a single service
docker compose -f docker/docker-compose.prod.yml build backend

# Tag + push
docker build -f docker/backend/Dockerfile.prod -t ghcr.io/acme/qp-backend:1.4.2 .
docker push ghcr.io/acme/qp-backend:1.4.2

# Rolling restart of just the backend
docker compose -f docker/docker-compose.prod.yml up -d --no-deps --build backend

# Scale workers horizontally
docker compose -f docker/docker-compose.prod.yml up -d --scale worker=8
```

The same images run unchanged on Kubernetes, ECS, Nomad, or Swarm — the
Compose file is a reference topology, not a coupling.

## Health checks

| Service   | Endpoint / Command                           |
| --------- | -------------------------------------------- |
| backend   | `GET /api/v1/livez` and `/api/v1/readyz`     |
| frontend  | `GET /healthz` (served by nginx)             |
| gateway   | `GET /healthz`                               |
| worker    | `pgrep -f workers.worker`                    |
| postgres  | `pg_isready`                                 |
| redis     | `redis-cli ping`                             |
| qdrant    | `GET /readyz`                                |

Compose surfaces these via `docker ps` `STATUS` column; orchestrators
(K8s, ECS) can reuse the same HTTP paths as `livenessProbe` / `readinessProbe`.

## Environment variables

- `.env.example` — development defaults
- `.env.production.example` — production template

Required in production (no safe default):

- `POSTGRES_PASSWORD` — Postgres will refuse to start without it
- `APP_SECRET_KEY` — generate with `openssl rand -hex 32`
- `LLM_API_KEY` — if LLM features are enabled

Scale/runtime tunables: `WEB_CONCURRENCY`, `WORKER_CONCURRENCY`,
`BACKEND_REPLICAS`, `WORKER_REPLICAS`, `GUNICORN_TIMEOUT`, `GATEWAY_PORT`.

## Migrations

Migrations run inside the backend image so they use the same dependency
set as the app:

```bash
docker compose -f docker/docker-compose.prod.yml run --rm backend \
  alembic -c /app/backend/alembic.ini upgrade head
```

## CLI image

```bash
docker build -f docker/cli/Dockerfile -t qp-cli:latest .
docker run --rm -it -v "$PWD":/work qp-cli:latest analyze /work
```

## Logs, restarts, resource limits

All long-running services in `docker-compose.prod.yml` inherit:

- `restart: unless-stopped`
- `logging: json-file`, 10 MB × 5 files rotation
- Per-service `deploy.resources.limits` (CPU + memory)

## Security posture

- Non-root users in every application image (`app`, `qp`, uid 1001)
- Only the gateway publishes host ports
- Security headers set at nginx (frontend + gateway)
- Multi-stage builds — no compilers or build tools in runtime layers
- `.dockerignore` excludes `.env*`, `.git`, `node_modules`, caches
