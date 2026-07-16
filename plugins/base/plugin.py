"""Plugin contract."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PluginMetadata:
    name: str
    version: str
    description: str = ""


class IPlugin(ABC):
    """Base plugin interface. All engines and integrations implement this."""

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata: ...

    @abstractmethod
    async def initialize(self, config: dict[str, Any]) -> None: ...

    @abstractmethod
    async def execute(self, payload: dict[str, Any]) -> dict[str, Any]: ...

    async def shutdown(self) -> None:  # pragma: no cover - default no-op
        return None
