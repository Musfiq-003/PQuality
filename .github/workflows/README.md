# CI/CD Pipelines

Production-ready GitHub Actions workflows for the AI Software Quality Platform.

## Workflows

| File | Trigger | Purpose |
| --- | --- | --- |
| `ci.yml` | push / PR to `main`, `develop` | Lint, typecheck, tests (frontend + backend + engines), security scans |
| `docker.yml` | push to `main`, tags `v*.*.*`, PR | Multi-image Docker build & push to GHCR with SBOM + provenance + Trivy scan |
| `release.yml` | tag `v*.*.*` or manual | Verify → GitHub Release → images → SDK publish |
| `codeql.yml` | push / PR / weekly | CodeQL security analysis (Python + TS) |

## Jobs at a glance

### `ci.yml`
- **frontend**: `bun install --frozen-lockfile` → `eslint` → `tsgo --noEmit` → `vite build`
- **backend**: Postgres 16 + Redis 7 service containers → `ruff check` + `ruff format --check` → `mypy` → `pytest --cov`
- **engines**: pytest across `engines/` and `agents/`
- **security**: Trivy filesystem scan (SARIF → GitHub Security tab) + Gitleaks secret detection

Concurrency groups cancel stale runs on the same ref. All jobs pin action
versions and set `timeout-minutes`.

### `docker.yml`
Matrix build of every service image (`backend`, `worker`, `frontend`, `cli`)
with Buildx + GHA layer cache. Images are tagged with:
- branch name, PR number, semver, short SHA
- `latest` on the default branch

Every push produces an SBOM and build provenance attestation, then Trivy
scans the pushed image for CRITICAL/HIGH CVEs.

### `release.yml`
Runs the full CI pipeline as a reusable workflow, generates a changelog
between the previous tag and the new tag, creates the GitHub Release
(auto-detects `-rc` / `-beta` / `-alpha` prereleases), rebuilds all images
under the new tag, and builds the Python SDK wheel. PyPI publish is wired
but commented until `PYPI_API_TOKEN` is configured.

## Required secrets

| Secret | Used by | Notes |
| --- | --- | --- |
| `GITHUB_TOKEN` | all | Provided automatically |
| `PYPI_API_TOKEN` | `release.yml` (optional) | Uncomment SDK publish step |

## Cutting a release

```bash
git tag -a v1.2.3 -m "v1.2.3"
git push origin v1.2.3
```

The tag triggers `release.yml`, which chains CI → GitHub Release → Docker
images → SDK build.

## Local parity

- `bun run lint && bun run build` mirrors the frontend job
- `cd backend && ruff check . && mypy app && pytest` mirrors the backend job
- `docker compose -f docker/docker-compose.prod.yml build` mirrors the image job
