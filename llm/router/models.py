"""Data models for the AI Model Router."""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ModelKind(str, Enum):
    """Deployment/family classification for a candidate model."""

    LOCAL = "local"          # runs on-device (e.g. Ollama)
    CLOUD = "cloud"          # generic hosted LLM
    SPECIALIZED = "specialized"  # task-tuned model (code, embeddings, vision, etc.)


class TaskType(str, Enum):
    """Coarse task categories the router understands."""

    CHAT = "chat"
    CODE = "code"
    REASONING = "reasoning"
    SUMMARIZATION = "summarization"
    EXTRACTION = "extraction"
    CLASSIFICATION = "classification"
    EMBEDDING = "embedding"
    VISION = "vision"
    AUDIO = "audio"
    TRANSLATION = "translation"
    AGENT = "agent"
    GENERAL = "general"


class ModelCandidate(BaseModel):
    """Static description of a model the router can select."""

    name: str = Field(..., description="Provider-qualified model id, e.g. 'openrouter/openai/gpt-4o-mini'.")
    provider: str
    kind: ModelKind = ModelKind.CLOUD
    tasks: list[TaskType] = Field(default_factory=lambda: [TaskType.GENERAL])
    # Capabilities
    context_window: int = 8_192
    max_output_tokens: int = 4_096
    supports_streaming: bool = True
    supports_tools: bool = False
    supports_vision: bool = False
    supports_audio: bool = False
    # Performance / economics (rough, provider-published or measured).
    # Cost is USD per 1M tokens; latency is expected time-to-first-token (ms).
    input_cost_per_mtok: float = 0.0
    output_cost_per_mtok: float = 0.0
    avg_latency_ms: float = 500.0
    quality: float = Field(0.5, ge=0.0, le=1.0, description="Relative quality score 0..1.")
    # Complexity range this model can reasonably handle, 0..1.
    min_complexity: float = 0.0
    max_complexity: float = 1.0
    # Free-form tags for user filters (e.g. "offline", "private", "eu").
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RoutingRequest(BaseModel):
    """Input describing the task to route."""

    task: TaskType = TaskType.GENERAL
    complexity: float = Field(0.5, ge=0.0, le=1.0)
    context_tokens: int = Field(0, ge=0)
    expected_output_tokens: int = Field(512, ge=0)
    max_latency_ms: float | None = Field(None, description="Hard latency ceiling (ms) if any.")
    max_cost_usd: float | None = Field(None, description="Hard cost ceiling per request (USD).")
    require_streaming: bool = False
    require_tools: bool = False
    require_vision: bool = False
    require_audio: bool = False
    prefer_local: bool = False
    prefer_kind: ModelKind | None = None
    allowed_providers: list[str] | None = None
    denied_providers: list[str] | None = None
    required_tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RoutingDecision(BaseModel):
    """Structured router output."""

    model: str
    provider: str
    kind: ModelKind
    score: float
    estimated_cost_usd: float
    estimated_latency_ms: float
    reasons: list[str] = Field(default_factory=list)
    fallbacks: list[str] = Field(default_factory=list)
    candidate: ModelCandidate
