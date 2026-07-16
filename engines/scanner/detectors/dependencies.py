"""Dependency detection across common ecosystems."""
from __future__ import annotations

import json
from pathlib import Path

from engines.scanner.models import Dependency
from engines.scanner.plugin import ScanContext, ScannerPlugin


class DependencyDetector(ScannerPlugin):
    name = "dependencies"
    order = 30

    def run(self, ctx: ScanContext) -> None:
        deps: list[Dependency] = []
        for path in ctx.files:
            rel = path.relative_to(ctx.root).as_posix()
            match path.name:
                case "package.json":
                    deps.extend(self._npm(path, rel))
                case "pyproject.toml":
                    deps.extend(self._pyproject(path, rel))
                case "requirements.txt":
                    deps.extend(self._requirements(path, rel))
                case "Cargo.toml":
                    deps.extend(self._cargo(path, rel))
                case "go.mod":
                    deps.extend(self._gomod(path, rel))
        ctx.result.dependencies = deps

    @staticmethod
    def _npm(path: Path, rel: str) -> list[Dependency]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        out: list[Dependency] = []
        for scope_key, scope in (
            ("dependencies", "runtime"),
            ("devDependencies", "dev"),
            ("peerDependencies", "peer"),
            ("optionalDependencies", "optional"),
        ):
            for name, version in (data.get(scope_key) or {}).items():
                out.append(
                    Dependency(
                        name=name,
                        version=str(version),
                        ecosystem="npm",
                        scope=scope,  # type: ignore[arg-type]
                        source_file=rel,
                    )
                )
        return out

    @staticmethod
    def _pyproject(path: Path, rel: str) -> list[Dependency]:
        try:
            import tomllib
        except ImportError:  # pragma: no cover
            return []
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        out: list[Dependency] = []
        for spec in data.get("project", {}).get("dependencies", []) or []:
            out.append(_pep508(spec, rel, "runtime"))
        for group in (data.get("project", {}).get("optional-dependencies") or {}).values():
            for spec in group:
                out.append(_pep508(spec, rel, "dev"))
        return out

    @staticmethod
    def _requirements(path: Path, rel: str) -> list[Dependency]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out: list[Dependency] = []
        for line in lines:
            token = line.strip()
            if not token or token.startswith("#") or token.startswith("-"):
                continue
            out.append(_pep508(token, rel, "runtime"))
        return out

    @staticmethod
    def _cargo(path: Path, rel: str) -> list[Dependency]:
        try:
            import tomllib
        except ImportError:  # pragma: no cover
            return []
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        out: list[Dependency] = []
        for name, spec in (data.get("dependencies") or {}).items():
            version = spec if isinstance(spec, str) else (spec.get("version") if isinstance(spec, dict) else None)
            out.append(Dependency(name=name, version=version, ecosystem="cargo", source_file=rel))
        return out

    @staticmethod
    def _gomod(path: Path, rel: str) -> list[Dependency]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out: list[Dependency] = []
        in_block = False
        for raw in lines:
            line = raw.strip()
            if line.startswith("require ("):
                in_block = True
                continue
            if in_block and line == ")":
                in_block = False
                continue
            if line.startswith("require "):
                parts = line.split()[1:]
                if len(parts) >= 2:
                    out.append(
                        Dependency(name=parts[0], version=parts[1], ecosystem="go", source_file=rel)
                    )
            elif in_block and line:
                parts = line.split()
                if len(parts) >= 2:
                    out.append(
                        Dependency(name=parts[0], version=parts[1], ecosystem="go", source_file=rel)
                    )
        return out


def _pep508(spec: str, rel: str, scope: str) -> Dependency:
    token = spec.split(";")[0].split("[")[0].strip()
    name = token
    version: str | None = None
    for sep in ("==", ">=", "<=", "~=", "!=", ">", "<"):
        if sep in token:
            name, version = token.split(sep, 1)
            version = sep + version
            break
    return Dependency(
        name=name.strip(),
        version=version.strip() if version else None,
        ecosystem="pypi",
        scope=scope,  # type: ignore[arg-type]
        source_file=rel,
    )
