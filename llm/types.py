"""Unified request/response types for the LLM gateway."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class LLMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


Role = Literal["system", "user", "assistant", "tool"]


class Message(LLMModel):
    role: Role
    content: str
    name: str | None = None
    tool_call_id: str | None = None


class Tool(LLMModel):
    type: Literal["function"] = "function"
    function: dict[str, Any]


class ChatRequest(LLMModel):
    model: str
    messages: list[Message]
    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    stop: list[str] | None = None
    stream: bool = False
    tools: list[Tool] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)


class Usage(LLMModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class Cost(LLMModel):
    input_usd: float = 0.0
    output_usd: float = 0.0
    total_usd: float = 0.0
    currency: str = "USD"


class ChatChoice(LLMModel):
    index: int = 0
    message: Message
    finish_reason: str | None = None


class ChatResponse(LLMModel):
    id: str
    model: str
    provider: str
    created_at: datetime
    choices: list[ChatChoice]
    usage: Usage = Field(default_factory=Usage)
    cost: Cost = Field(default_factory=Cost)
    raw: dict[str, Any] | None = None


class ChatChunk(LLMModel):
    id: str
    model: str
    provider: str
    delta: str = ""
    finish_reason: str | None = None
    usage: Usage | None = None
    raw: dict[str, Any] | None = None


@dataclass
class ProviderInfo:
    name: str
    supports_streaming: bool = True
    supports_tools: bool = False
    default_model: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
