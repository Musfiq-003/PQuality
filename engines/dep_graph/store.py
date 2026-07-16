"""Pluggable persistence for `DependencyGraph` results."""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path

from engines.dep_graph.models import DependencyGraph


class GraphStore(ABC):
    @abstractmethod
    def save(self, graph: DependencyGraph, *, key: str) -> str: ...

    @abstractmethod
    def load(self, key: str) -> DependencyGraph | None: ...


class JSONFileGraphStore(GraphStore):
    """Store one graph per key as JSON under a directory."""

    def __init__(self, base_dir: str | Path) -> None:
        self._base = Path(base_dir).resolve()
        self._base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe = key.replace("/", "_").replace("\\", "_")
        return self._base / f"{safe}.json"

    def save(self, graph: DependencyGraph, *, key: str) -> str:
        path = self._path(key)
        path.write_text(
            json.dumps(graph.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return str(path)

    def load(self, key: str) -> DependencyGraph | None:
        path = self._path(key)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return DependencyGraph.model_validate(data)


class InMemoryGraphStore(GraphStore):
    def __init__(self) -> None:
        self._items: dict[str, DependencyGraph] = {}

    def save(self, graph: DependencyGraph, *, key: str) -> str:
        self._items[key] = graph
        return f"memory://{key}"

    def load(self, key: str) -> DependencyGraph | None:
        return self._items.get(key)
