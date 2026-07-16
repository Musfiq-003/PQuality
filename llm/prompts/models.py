"""Data models for the Prompt Builder."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class PromptRole(str, Enum):
    SYSTEM = "system"
    DEVELOPER = "developer"
    USER = "user"
    ASSISTANT = "assistant"


class FewShotExample(BaseModel):
    """A single input/output demonstration."""

    user: str
    assistant: str
    name: str | None = None
    tags: list[str] = Field(default_factory=list)


class ContextBlock(BaseModel):
    """A piece of retrieval / injected context."""

    content: str
    source: str | None = None
    score: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class PromptVersion(BaseModel):
    """Immutable snapshot of a template."""

    version: str
    template_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    system: str | None = None
    developer: str | None = None
    user: str | None = None
    variables: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RenderedPrompt(BaseModel):
    """Final structured output that can be fed to a chat provider."""

    messages: list[dict[str, str]]
    markdown: str
    variables: dict[str, Any] = Field(default_factory=dict)
    template_id: str | None = None
    version: str | None = None
