"""Safe variable-substitution templates.

Uses `{{ variable }}` and `{{ variable | default }}` syntax. Missing
required variables raise `TemplateError`. No arbitrary code execution.
"""
from __future__ import annotations

import re
from typing import Any

_TAG = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_.]*)\s*(?:\|\s*([^}]*?)\s*)?}}")


class TemplateError(ValueError):
    """Raised when required variables are missing or resolution fails."""


class PromptTemplate:
    """Small, deterministic templating engine (no Jinja dependency)."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.variables: list[str] = sorted({m.group(1) for m in _TAG.finditer(source)})

    def render(self, variables: dict[str, Any] | None = None, *, strict: bool = True) -> str:
        vars_ = variables or {}

        def _lookup(path: str) -> Any:
            cur: Any = vars_
            for part in path.split("."):
                if isinstance(cur, dict) and part in cur:
                    cur = cur[part]
                elif hasattr(cur, part):
                    cur = getattr(cur, part)
                else:
                    return _MISSING
            return cur

        def _sub(m: re.Match[str]) -> str:
            name = m.group(1)
            default = m.group(2)
            value = _lookup(name)
            if value is _MISSING:
                if default is not None:
                    return default
                if strict:
                    raise TemplateError(f"Missing template variable: {name!r}")
                return ""
            return str(value)

        return _TAG.sub(_sub, self.source)


_MISSING = object()
