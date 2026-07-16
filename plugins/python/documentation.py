"""Documentation extractor: docstrings + signatures from AST parser output."""
from __future__ import annotations

from pathlib import Path

from engines.ast_parser import ASTParser, ModuleInfo


class DocumentationExtractor:
    """Extract structured documentation from a Python project."""

    def __init__(self, *, ast_parser: ASTParser | None = None) -> None:
        self._ast = ast_parser or ASTParser()

    def extract(self, root: str | Path) -> dict:
        parse = self._ast.parse_directory(root)
        return {
            "root": str(Path(root).resolve()),
            "modules": [self._module_doc(m) for m in parse.modules],
            "stats": parse.stats,
        }

    def _module_doc(self, mod: ModuleInfo) -> dict:
        return {
            "path": mod.path,
            "module": mod.module,
            "docstring": mod.docstring,
            "classes": [
                {
                    "name": c.qualified_name,
                    "bases": c.bases,
                    "docstring": c.docstring,
                    "methods": [
                        {
                            "name": m.qualified_name,
                            "signature": self._signature(m),
                            "docstring": m.docstring,
                            "is_async": m.is_async,
                            "is_static": m.is_static,
                            "is_classmethod": m.is_classmethod,
                        }
                        for m in c.methods
                    ],
                }
                for c in mod.classes
            ],
            "functions": [
                {
                    "name": f.qualified_name,
                    "signature": self._signature(f),
                    "docstring": f.docstring,
                    "is_async": f.is_async,
                }
                for f in mod.functions
            ],
        }

    @staticmethod
    def _signature(fn) -> str:
        parts: list[str] = []
        for p in fn.parameters:
            piece = p.name
            if p.annotation:
                piece += f": {p.annotation}"
            if p.default is not None:
                piece += f" = {p.default}"
            if p.kind == "vararg":
                piece = f"*{piece}"
            elif p.kind == "kwarg":
                piece = f"**{piece}"
            parts.append(piece)
        sig = f"({', '.join(parts)})"
        if fn.returns:
            sig += f" -> {fn.returns}"
        return sig
