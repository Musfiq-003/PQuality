"""Python-specific project scanner detector.

Registers into the ProjectScanner as a `ScannerPlugin`, adding python
project metadata (build system, package layout, virtualenvs) on top of
the generic scanner detectors.
"""
from __future__ import annotations

from pathlib import Path

from engines.scanner.plugin import ScanContext, ScannerPlugin


class PythonProjectScanner(ScannerPlugin):
    name = "python-project"
    order = 25

    MARKER_FILES = (
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "requirements.txt",
        "poetry.lock",
        "Pipfile",
        "Pipfile.lock",
        "tox.ini",
        "pytest.ini",
        "conftest.py",
    )
    VENV_MARKERS = ("pyvenv.cfg",)

    def run(self, ctx: ScanContext) -> None:
        info: dict = {
            "is_python_project": False,
            "build_system": None,
            "package_manager": None,
            "packages": [],
            "entry_points": [],
            "virtualenvs": [],
            "test_dirs": [],
            "src_layout": False,
        }
        root = ctx.root
        markers = {p.name for p in ctx.files if p.name in self.MARKER_FILES}

        if markers:
            info["is_python_project"] = True

        if "poetry.lock" in markers:
            info["package_manager"] = "poetry"
        elif "Pipfile.lock" in markers or "Pipfile" in markers:
            info["package_manager"] = "pipenv"
        elif (root / "uv.lock").exists():
            info["package_manager"] = "uv"
        elif "requirements.txt" in markers:
            info["package_manager"] = "pip"

        pyproject = root / "pyproject.toml"
        if pyproject.is_file():
            info["build_system"] = self._read_build_system(pyproject)
            info["entry_points"] = self._read_entry_points(pyproject)

        src_dir = root / "src"
        if src_dir.is_dir() and any(p.is_dir() and (p / "__init__.py").exists() for p in src_dir.iterdir()):
            info["src_layout"] = True
            info["packages"] = [p.name for p in src_dir.iterdir() if (p / "__init__.py").exists()]
        else:
            info["packages"] = [
                p.parent.name
                for p in ctx.files
                if p.name == "__init__.py" and p.parent.parent == root
            ]

        info["test_dirs"] = sorted(
            {
                str(p.parent.relative_to(root))
                for p in ctx.files
                if p.name.startswith("test_") and p.suffix == ".py"
            }
        )

        for path in ctx.files:
            if path.name in self.VENV_MARKERS:
                info["virtualenvs"].append(str(path.parent.relative_to(root)))

        ctx.result.stats["python_project"] = 1 if info["is_python_project"] else 0
        # Attach as a diagnostic-friendly extra on the result via `stats` is too coarse;
        # expose through the ignore-safe mechanism: the scanner's `result` object doesn't
        # have arbitrary extras, so we serialize into `stats` counters + language stats,
        # and let higher-level callers query the Python plugin directly for full metadata.
        # We still stash the full struct on the context for consumers within this pipeline:
        ctx.options.setdefault("_python_project_info", info)

    @staticmethod
    def _read_build_system(pyproject: Path) -> str | None:
        try:
            import tomllib
        except ImportError:  # pragma: no cover
            return None
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        backend = (data.get("build-system") or {}).get("build-backend")
        return backend

    @staticmethod
    def _read_entry_points(pyproject: Path) -> list[str]:
        try:
            import tomllib
        except ImportError:  # pragma: no cover
            return []
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        scripts = (data.get("project") or {}).get("scripts") or {}
        return sorted(f"{k}={v}" for k, v in scripts.items())
