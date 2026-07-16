"""Prompt template registry with semantic versioning."""
from __future__ import annotations

from typing import Iterable

from llm.prompts.models import PromptVersion


class PromptRegistry:
    """In-memory registry storing all versions of a template by id.

    Versions are stored in insertion order; `latest()` returns the most
    recently registered version for a template id.
    """

    def __init__(self, versions: Iterable[PromptVersion] | None = None) -> None:
        self._by_id: dict[str, dict[str, PromptVersion]] = {}
        for v in versions or []:
            self.register(v)

    def register(self, version: PromptVersion) -> PromptVersion:
        versions = self._by_id.setdefault(version.template_id, {})
        if version.version in versions:
            raise ValueError(
                f"Version {version.version!r} already registered for "
                f"template {version.template_id!r}"
            )
        versions[version.version] = version
        return version

    def get(self, template_id: str, version: str) -> PromptVersion:
        try:
            return self._by_id[template_id][version]
        except KeyError as exc:
            raise KeyError(f"Unknown template/version: {template_id}@{version}") from exc

    def latest(self, template_id: str) -> PromptVersion:
        versions = self._by_id.get(template_id)
        if not versions:
            raise KeyError(f"Unknown template: {template_id}")
        # Insertion order is preserved; last inserted = latest.
        return next(reversed(versions.values()))

    def versions(self, template_id: str) -> list[str]:
        return list(self._by_id.get(template_id, {}).keys())

    def templates(self) -> list[str]:
        return list(self._by_id.keys())

    def unregister(self, template_id: str, version: str | None = None) -> None:
        if version is None:
            self._by_id.pop(template_id, None)
            return
        versions = self._by_id.get(template_id)
        if versions:
            versions.pop(version, None)
            if not versions:
                self._by_id.pop(template_id, None)
