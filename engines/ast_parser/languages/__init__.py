"""Built-in language parsers."""
from __future__ import annotations

from engines.ast_parser.languages.python import PythonParser

BUILTIN_PARSERS = (PythonParser,)

__all__ = ["BUILTIN_PARSERS", "PythonParser"]
