"""Python language plugin: registers Python capabilities with the host."""
from __future__ import annotations

from typing import Any

from engines.ast_parser import ASTParser
from engines.ast_parser.languages.python import PythonParser as ASTPythonParser
from engines.scanner import ProjectScanner
from plugins.api import Plugin
from plugins.manifest import PluginManifest
from plugins.python.analyzer import PythonQualityAnalyzer
from plugins.python.coverage import CoverageRunner
from plugins.python.documentation import DocumentationExtractor
from plugins.python.formatting import RuffFormatter
from plugins.python.linting import RuffLinter
from plugins.python.scanner import PythonProjectScanner
from plugins.python.testing import PytestRunner


def manifest() -> PluginManifest:
    return PluginManifest(
        name="python",
        version="0.1.0",
        description="Python language support: scan, parse, test, coverage, lint, format, docs.",
        api=">=1.0,<2.0",
        entry_point="plugins.python.plugin:PythonLanguagePlugin",
        kind="engine",
        tags=["language", "python"],
        default_config={
            "lint": {"select": None, "ignore": None, "config": None},
            "format": {"config": None},
            "coverage": {"source": ["."]},
            "analyzer": {
                "max_complexity": 10,
                "max_function_length": 60,
                "max_parameters": 5,
                "max_nesting": 4,
                "include_tests": True,
            },
        },
    )


class PythonLanguagePlugin(Plugin):
    """Wires Python-specific implementations into the host services."""

    kind = "python"

    async def on_load(self) -> None:
        cfg = self.context.config
        # Wire the AST language parser
        ast_parser: ASTParser | None = self.context.services.get("ast_parser")
        if isinstance(ast_parser, ASTParser) and "python" not in ast_parser.registry.languages():
            ast_parser.registry.register(ASTPythonParser())

        # Wire the project scanner detector
        scanner: ProjectScanner | None = self.context.services.get("project_scanner")
        if isinstance(scanner, ProjectScanner):
            names = {p.name for p in scanner.registry.all()}
            if PythonProjectScanner.name not in names:
                scanner.registry.register(PythonProjectScanner())

        # Publish Python-specific components on the context so hosts can grab them.
        analyzer_cfg = cfg.get("analyzer", {}) or {}
        self.context.services["python.analyzer"] = PythonQualityAnalyzer(
            max_complexity=analyzer_cfg.get("max_complexity", 10),
            max_function_length=analyzer_cfg.get("max_function_length", 60),
            max_parameters=analyzer_cfg.get("max_parameters", 5),
            max_nesting=analyzer_cfg.get("max_nesting", 4),
            include_tests=analyzer_cfg.get("include_tests", True),
            exclude=analyzer_cfg.get("exclude"),
        )
        self.context.services["python.testing"] = PytestRunner()
        self.context.services["python.coverage"] = CoverageRunner(
            source=cfg.get("coverage", {}).get("source", ["."])
        )
        self.context.services["python.linting"] = RuffLinter(
            config=cfg.get("lint", {}).get("config")
        )
        self.context.services["python.formatting"] = RuffFormatter(
            config=cfg.get("format", {}).get("config")
        )
        self.context.services["python.documentation"] = DocumentationExtractor(
            ast_parser=ast_parser if isinstance(ast_parser, ASTParser) else None
        )

    async def on_config_change(self, new_config: dict[str, Any]) -> None:
        # Rebuild tool wrappers whose settings changed.
        self.context.services["python.linting"] = RuffLinter(
            config=new_config.get("lint", {}).get("config")
        )
        self.context.services["python.formatting"] = RuffFormatter(
            config=new_config.get("format", {}).get("config")
        )
        self.context.services["python.coverage"] = CoverageRunner(
            source=new_config.get("coverage", {}).get("source", ["."])
        )

    async def on_disable(self) -> None:
        for key in list(self.context.services):
            if key.startswith("python."):
                self.context.services.pop(key, None)
