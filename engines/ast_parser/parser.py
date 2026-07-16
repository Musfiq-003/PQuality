"""ASTParser: orchestrates per-language parsers and graph builders."""
from __future__ import annotations

from pathlib import Path

from engines.ast_parser.graph import build_call_graph, build_dependency_graph
from engines.ast_parser.languages import BUILTIN_PARSERS
from engines.ast_parser.models import ModuleInfo, ParseResult
from engines.ast_parser.plugin import LanguageParserRegistry


class ASTParser:
    """Facade over language-specific parsers and graph builders."""

    def __init__(
        self,
        *,
        registry: LanguageParserRegistry | None = None,
        load_entry_points: bool = True,
    ) -> None:
        self.registry = registry or LanguageParserRegistry()
        registered = set(self.registry.languages())
        for cls in BUILTIN_PARSERS:
            if cls.language not in registered:
                self.registry.register(cls())
        if load_entry_points:
            self.registry.load_entry_points()

    def parse_file(self, path: str | Path, *, root: str | Path | None = None) -> ModuleInfo | None:
        p = Path(path).resolve()
        r = Path(root).resolve() if root else p.parent
        parser = self.registry.for_path(p)
        if parser is None:
            return None
        return parser.parse(p, root=r)

    def parse_paths(
        self, paths: list[str | Path], *, root: str | Path
    ) -> ParseResult:
        root_path = Path(root).resolve()
        modules: list[ModuleInfo] = []
        diagnostics: list[str] = []

        for raw in paths:
            p = Path(raw)
            parser = self.registry.for_path(p)
            if parser is None:
                continue
            try:
                modules.append(parser.parse(p.resolve(), root=root_path))
            except Exception as exc:  # noqa: BLE001
                diagnostics.append(f"{p}: {type(exc).__name__}: {exc}")

        return ParseResult(
            root=str(root_path),
            modules=modules,
            call_graph=build_call_graph(modules),
            dependency_graph=build_dependency_graph(modules),
            stats={
                "modules": len(modules),
                "functions": sum(len(m.functions) for m in modules),
                "classes": sum(len(m.classes) for m in modules),
                "methods": sum(len(c.methods) for m in modules for c in m.classes),
                "imports": sum(len(m.imports) for m in modules),
            },
            diagnostics=diagnostics,
        )

    def parse_directory(self, root: str | Path) -> ParseResult:
        root_path = Path(root).resolve()
        paths: list[Path] = []
        for p in root_path.rglob("*"):
            if p.is_file() and self.registry.for_path(p):
                paths.append(p)
        return self.parse_paths([*paths], root=root_path)
