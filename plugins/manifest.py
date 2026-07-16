"""Plugin manifest — declarative metadata every plugin must publish."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from plugins.errors import PluginManifestError

# The plugin API version this framework exposes. Plugins declare the range
# they support in `manifest.api`; SemVer-ish rules apply via `packaging`.
FRAMEWORK_API_VERSION = "1.0.0"


class PluginManifest(BaseModel):
    """Declarative plugin manifest (loaded from pyproject entry-point or plugin.toml)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: str = Field(..., min_length=1, pattern=r"^[a-zA-Z][\w\-\.]*$")
    version: str = Field(..., min_length=1)
    description: str = ""
    author: str | None = None
    homepage: str | None = None
    license: str | None = None

    # e.g. ">=1.0,<2.0"
    api: str = Field(default=f">={FRAMEWORK_API_VERSION.split('.')[0]}.0,<2.0", alias="api")

    # Dotted path to a callable returning IPlugin, e.g. "my_pkg.plugin:Plugin"
    entry_point: str

    # Other plugin names this plugin depends on.
    requires: list[str] = Field(default_factory=list)

    # Capabilities the plugin requests (opaque strings validated by host).
    permissions: list[str] = Field(default_factory=list)

    # Category/tags used by hosts to filter plugins.
    kind: Literal["engine", "scanner", "cli", "llm", "integration", "other"] = "other"
    tags: list[str] = Field(default_factory=list)

    # Free-form default configuration merged into PluginContext.config.
    default_config: dict[str, Any] = Field(default_factory=dict)

    @field_validator("entry_point")
    @classmethod
    def _validate_entry_point(cls, v: str) -> str:
        if ":" not in v:
            raise ValueError("entry_point must be of the form 'module.path:callable'")
        return v

    @classmethod
    def from_file(cls, path: str | Path) -> "PluginManifest":
        p = Path(path)
        if not p.is_file():
            raise PluginManifestError(f"manifest not found: {p}")
        try:
            import tomllib
        except ImportError as e:  # pragma: no cover
            raise PluginManifestError("tomllib required (Python 3.11+)") from e
        try:
            data = tomllib.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise PluginManifestError(f"invalid manifest {p}: {e}") from e
        section = data.get("plugin", data)
        try:
            return cls.model_validate(section)
        except Exception as e:  # noqa: BLE001
            raise PluginManifestError(f"invalid manifest {p}: {e}") from e
