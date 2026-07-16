"""Language plugin contract for AST parsers.

Third-party language parsers register via entry-point group
`qp.ast_parsers`. Each plugin implements `LanguageParser` and advertises
the file extensions it handles.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from importlib.metadata import entry_points
from pathlib import Path
from typing import ClassVar

from engines.ast_parser.models import ModuleInfo

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "qp.ast_parsers"


class LanguageParser(ABC):
    language: ClassVar[str]
    extensions: ClassVar[tuple[str, ...]]

    def supports(self, path: Path) -> bool:
        return path.suffix.lower() in self.extensions

    @abstractmethod
    def parse(self, path: Path, *, root: Path) -> ModuleInfo: ...


class LanguageParserRegistry:
    def __init__(self) -> None:
        self._parsers: list[LanguageParser] = []

    def register(self, parser: LanguageParser) -> None:
        self._parsers.append(parser)

    def for_path(self, path: Path) -> LanguageParser | None:
        for p in self._parsers:
            if p.supports(path):
                return p
        return None

    def languages(self) -> list[str]:
        return [p.language for p in self._parsers]

    def load_entry_points(self) -> list[str]:
        loaded: list[str] = []
        try:
            eps = entry_points(group=ENTRY_POINT_GROUP)
        except TypeError:  # pragma: no cover
            eps = entry_points().get(ENTRY_POINT_GROUP, [])  # type: ignore[assignment]
        for ep in eps:
            try:
                parser_cls = ep.load()
                self.register(parser_cls())
                loaded.append(ep.name)
            except Exception as exc:  # noqa: BLE001
                logger.warning("ast parser plugin failed: %s (%s)", ep.name, exc)
        return loaded
