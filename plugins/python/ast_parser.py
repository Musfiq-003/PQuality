"""Re-export the Python AST parser as a plugin-managed component."""
from __future__ import annotations

from engines.ast_parser.languages.python import PythonParser

__all__ = ["PythonParser"]
