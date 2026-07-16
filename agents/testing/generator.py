"""LLM-backed test generator."""
from __future__ import annotations

from pathlib import Path

from llm.gateway import LLMGateway
from llm.prompts import PromptBuilder
from llm.types import ChatRequest, Message


class TestGenerator:
    """Generates unit tests for a source file using the LLM gateway."""

    SYSTEM = (
        "You are a senior Python test engineer. Given a source module, "
        "produce a complete, runnable pytest test module that covers the "
        "public API. Prefer parametrization, cover edge cases, and keep "
        "tests fast and hermetic (no network, no filesystem outside tmp_path). "
        "Return only Python code inside a single ```python code block."
    )

    def __init__(self, gateway, *,
                 model: str = "ollama/qwen2.5-coder") -> None:
        self.gateway = gateway

        self.model = model

    async def generate(
        self,
        *,
        source_path: str,
        framework: str = "pytest",
        style: str = "unit",
        output_path: str | None = None,
    ) -> tuple[str, str | None]:
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(source_path)
        source_text = src.read_text(encoding="utf-8")

        rendered = (
            PromptBuilder(template_id="testing.generate", version="1")
            .system(self.SYSTEM)
            .developer(
                f"Framework: {framework}\nStyle: {style}\n"
                "Import the module under test with its real dotted path."
            )
            .add_context(source_text, source=str(src))
            .user(
                f"Write a {style} test suite for `{src.name}`. "
                "Aim for meaningful assertions, not trivial ones."
            )
            .build()
        )

        response = await self.gateway.chat(ChatRequest(
            model=self.model,
            messages=[Message(role=m["role"], content=m["content"])
                      for m in rendered.messages],
            temperature=0.2,
        ))
        text = response.choices[0].message.content if response.choices else ""
        code = self._extract_code(text or "")

        written: str | None = None
        if output_path:
            out = Path(output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(code, encoding="utf-8")
            written = str(out)
        return code, written

    @staticmethod
    def _extract_code(text: str) -> str:
        import re
        m = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL)
        return (m.group(1) if m else text).strip() + "\n"
