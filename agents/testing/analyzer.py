"""LLM-assisted failure analyzer with a deterministic fallback."""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from agents.testing.models import FailureRecord
from llm.gateway import LLMGateway
from llm.prompts import PromptBuilder
from llm.types import ChatRequest, Message


class FailureAnalysis(BaseModel):
    nodeid: str
    category: str = "unknown"       # e.g. AssertionError, ImportError, Timeout
    likely_cause: str = ""
    suggested_fix: str = ""
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


_EXC_RE = re.compile(r"^(?P<cls>[A-Z][A-Za-z0-9_]*(?:Error|Exception))\b",
                     re.MULTILINE)


class FailureAnalyzer:
    """Classifies failures with a regex heuristic, optionally enriched by the LLM."""

    def __init__(self, gateway=None, *,
                 model: str = "ollama/qwen2.5-coder") -> None:
        self.gateway = gateway
        self.model = model


    async def analyze(self, failures: list[FailureRecord]) -> list[FailureAnalysis]:
        return [await self._analyze_one(f) for f in failures]

    async def _analyze_one(self, f: FailureRecord) -> FailureAnalysis:
        category = self._category(f)
        base = FailureAnalysis(
            nodeid=f.nodeid,
            category=category,
            likely_cause=f.message or "unspecified failure",
            suggested_fix=self._heuristic_fix(category),
            confidence=0.4,
        )
        if self.gateway is None:
            return base

        rendered = (
            PromptBuilder(template_id="testing.analyze", version="1")
            .system(
                "You are a senior Python engineer diagnosing a failing pytest test. "
                "Return a concise root cause and the smallest concrete fix. "
                "Be specific; avoid generic advice."
            )
            .developer(
                "Answer as JSON: "
                '{"category": str, "likely_cause": str, '
                '"suggested_fix": str, "confidence": number 0..1}'
            )
            .add_context(f.traceback or f.message or "", source=f.file or f.nodeid)
            .user(f"Test node: {f.nodeid}\nMessage: {f.message or ''}")
            .build()
        )
        try:
            response = await self.gateway.chat(ChatRequest(
                model=self.model,
                messages=[Message(role=m["role"], content=m["content"])
                          for m in rendered.messages],
                temperature=0.1,
            ))
            payload = response.choices[0].message.content if response.choices else ""
            parsed = self._extract_json(payload or "")
            if parsed:
                return FailureAnalysis(
                    nodeid=f.nodeid,
                    category=str(parsed.get("category") or category),
                    likely_cause=str(parsed.get("likely_cause") or base.likely_cause),
                    suggested_fix=str(parsed.get("suggested_fix") or base.suggested_fix),
                    confidence=float(parsed.get("confidence", 0.6)),
                )
        except Exception:
            return base
        return base

    # ---- heuristics ----
    @staticmethod
    def _category(f: FailureRecord) -> str:
        blob = f"{f.message or ''}\n{f.traceback or ''}"
        m = _EXC_RE.search(blob)
        return m.group("cls") if m else "TestFailure"

    @staticmethod
    def _heuristic_fix(category: str) -> str:
        return {
            "AssertionError": "Verify the expected value; adjust the assertion or the code under test.",
            "ImportError": "Add the missing dependency or fix the import path.",
            "ModuleNotFoundError": "Install the missing package or fix the module path.",
            "AttributeError": "Confirm the attribute exists; check for typos or version drift.",
            "TypeError": "Check argument types and function signatures.",
            "TimeoutError": "Increase the timeout or optimize the tested code path.",
        }.get(category, "Inspect the traceback and reproduce locally.")

    @staticmethod
    def _extract_json(text: str) -> dict[str, Any] | None:
        import json
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
