"""Registry of routable model candidates."""
from __future__ import annotations

from llm.router.models import ModelCandidate, ModelKind, TaskType


class ModelRegistry:
    """In-memory catalog of `ModelCandidate`s."""

    def __init__(self, candidates: list[ModelCandidate] | None = None) -> None:
        self._by_name: dict[str, ModelCandidate] = {}
        for c in candidates or []:
            self.register(c)

    def register(self, candidate: ModelCandidate) -> None:
        self._by_name[candidate.name] = candidate

    def unregister(self, name: str) -> None:
        self._by_name.pop(name, None)

    def get(self, name: str) -> ModelCandidate | None:
        return self._by_name.get(name)

    def all(self) -> list[ModelCandidate]:
        return list(self._by_name.values())

    def __len__(self) -> int:  # pragma: no cover - trivial
        return len(self._by_name)


def default_registry() -> ModelRegistry:
    """Reasonable starter catalog spanning local/cloud/specialized."""
    return ModelRegistry(
        [
            # --- Local (Ollama) ---
            ModelCandidate(
                name="ollama/llama3.1:8b",
                provider="ollama",
                kind=ModelKind.LOCAL,
                tasks=[TaskType.CHAT, TaskType.GENERAL, TaskType.SUMMARIZATION],
                context_window=8_192,
                supports_tools=True,
                avg_latency_ms=250,
                quality=0.55,
                max_complexity=0.6,
                tags=["offline", "private"],
            ),
            ModelCandidate(
                name="ollama/qwen2.5-coder:7b",
                provider="ollama",
                kind=ModelKind.SPECIALIZED,
                tasks=[TaskType.CODE],
                context_window=32_768,
                supports_tools=True,
                avg_latency_ms=300,
                quality=0.65,
                max_complexity=0.75,
                tags=["offline", "private", "code"],
            ),
            # --- Cloud generalists ---
            ModelCandidate(
                name="openrouter/openai/gpt-4o-mini",
                provider="openrouter",
                kind=ModelKind.CLOUD,
                tasks=[TaskType.CHAT, TaskType.GENERAL, TaskType.EXTRACTION,
                       TaskType.CLASSIFICATION, TaskType.SUMMARIZATION, TaskType.AGENT],
                context_window=128_000,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_mtok=0.15,
                output_cost_per_mtok=0.60,
                avg_latency_ms=600,
                quality=0.75,
            ),
            ModelCandidate(
                name="openrouter/anthropic/claude-3.5-sonnet",
                provider="openrouter",
                kind=ModelKind.CLOUD,
                tasks=[TaskType.CHAT, TaskType.REASONING, TaskType.CODE,
                       TaskType.AGENT, TaskType.GENERAL],
                context_window=200_000,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_mtok=3.0,
                output_cost_per_mtok=15.0,
                avg_latency_ms=900,
                quality=0.92,
                min_complexity=0.3,
            ),
            ModelCandidate(
                name="openrouter/openai/gpt-4o",
                provider="openrouter",
                kind=ModelKind.CLOUD,
                tasks=[TaskType.CHAT, TaskType.REASONING, TaskType.AGENT,
                       TaskType.VISION, TaskType.GENERAL],
                context_window=128_000,
                supports_tools=True,
                supports_vision=True,
                input_cost_per_mtok=2.5,
                output_cost_per_mtok=10.0,
                avg_latency_ms=850,
                quality=0.9,
                min_complexity=0.3,
            ),
            # --- Specialized ---
            ModelCandidate(
                name="huggingface/sentence-transformers/all-MiniLM-L6-v2",
                provider="huggingface",
                kind=ModelKind.SPECIALIZED,
                tasks=[TaskType.EMBEDDING],
                context_window=512,
                supports_streaming=False,
                input_cost_per_mtok=0.01,
                avg_latency_ms=100,
                quality=0.7,
                tags=["embedding"],
            ),
            ModelCandidate(
                name="openrouter/openai/whisper-large-v3",
                provider="openrouter",
                kind=ModelKind.SPECIALIZED,
                tasks=[TaskType.AUDIO],
                context_window=0,
                supports_streaming=False,
                supports_audio=True,
                input_cost_per_mtok=0.0,
                avg_latency_ms=1500,
                quality=0.85,
                tags=["audio"],
            ),
        ]
    )
