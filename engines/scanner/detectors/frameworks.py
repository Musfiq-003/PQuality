"""Framework detection via marker files and manifest contents."""
from __future__ import annotations

import json
from pathlib import Path

from engines.scanner.models import Framework
from engines.scanner.plugin import ScanContext, ScannerPlugin

FILE_MARKERS: dict[str, str] = {
    "next.config.js": "Next.js",
    "next.config.ts": "Next.js",
    "next.config.mjs": "Next.js",
    "nuxt.config.ts": "Nuxt",
    "nuxt.config.js": "Nuxt",
    "svelte.config.js": "SvelteKit",
    "astro.config.mjs": "Astro",
    "remix.config.js": "Remix",
    "vite.config.ts": "Vite",
    "vite.config.js": "Vite",
    "angular.json": "Angular",
    "gatsby-config.js": "Gatsby",
    "manage.py": "Django",
    "pyproject.toml": None,  # inspected below
    "alembic.ini": "Alembic",
    "Gemfile": "Ruby",
    "artisan": "Laravel",
    "pom.xml": "Maven/Java",
    "build.gradle": "Gradle",
    "Cargo.toml": "Cargo/Rust",
    "go.mod": "Go modules",
    "Dockerfile": "Docker",
    "docker-compose.yml": "Docker Compose",
    "docker-compose.yaml": "Docker Compose",
}

NPM_FRAMEWORK_DEPS: dict[str, str] = {
    "next": "Next.js",
    "nuxt": "Nuxt",
    "@remix-run/react": "Remix",
    "@sveltejs/kit": "SvelteKit",
    "astro": "Astro",
    "@angular/core": "Angular",
    "react": "React",
    "vue": "Vue",
    "svelte": "Svelte",
    "vite": "Vite",
    "express": "Express",
    "fastify": "Fastify",
    "@nestjs/core": "NestJS",
    "@tanstack/react-router": "TanStack Router",
    "@tanstack/react-start": "TanStack Start",
    "tailwindcss": "TailwindCSS",
}

PY_FRAMEWORK_DEPS: dict[str, str] = {
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "starlette": "Starlette",
    "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic",
    "typer": "Typer",
    "celery": "Celery",
}


class FrameworkDetector(ScannerPlugin):
    name = "frameworks"
    order = 20

    def run(self, ctx: ScanContext) -> None:
        found: dict[str, Framework] = {}

        def add(name: str, *, version: str | None = None, evidence: str) -> None:
            fw = found.get(name)
            if fw:
                fw.evidence.append(evidence)
                if version and not fw.version:
                    fw.version = version
            else:
                found[name] = Framework(name=name, version=version, evidence=[evidence])

        for path in ctx.files:
            rel = path.relative_to(ctx.root).as_posix()
            marker = FILE_MARKERS.get(path.name)
            if marker:
                add(marker, evidence=rel)

            if path.name == "package.json":
                self._scan_package_json(path, rel, add)
            elif path.name == "pyproject.toml":
                self._scan_pyproject(path, rel, add)
            elif path.name == "requirements.txt":
                self._scan_requirements(path, rel, add)

        ctx.result.frameworks = sorted(found.values(), key=lambda f: f.name)

    @staticmethod
    def _scan_package_json(path: Path, rel: str, add) -> None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        deps: dict[str, str] = {}
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            deps.update(data.get(key) or {})
        for dep, version in deps.items():
            fw = NPM_FRAMEWORK_DEPS.get(dep)
            if fw:
                add(fw, version=str(version).lstrip("^~"), evidence=f"{rel}:{dep}")

    @staticmethod
    def _scan_pyproject(path: Path, rel: str, add) -> None:
        try:
            import tomllib  # py311+
        except ImportError:  # pragma: no cover
            return
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        deps: list[str] = []
        deps.extend(data.get("project", {}).get("dependencies", []) or [])
        for group in (data.get("project", {}).get("optional-dependencies") or {}).values():
            deps.extend(group)
        for dep in deps:
            token = dep.split(";")[0].split("[")[0].strip()
            name = token.split("==")[0].split(">=")[0].split("<")[0].split("~=")[0].strip().lower()
            fw = PY_FRAMEWORK_DEPS.get(name)
            if fw:
                add(fw, evidence=f"{rel}:{name}")

    @staticmethod
    def _scan_requirements(path: Path, rel: str, add) -> None:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for line in lines:
            token = line.strip()
            if not token or token.startswith("#"):
                continue
            name = token.split("==")[0].split(">=")[0].split("<")[0].strip().lower()
            fw = PY_FRAMEWORK_DEPS.get(name)
            if fw:
                add(fw, evidence=f"{rel}:{name}")
