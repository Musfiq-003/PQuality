"""Composable prompt builder with markdown output."""
from __future__ import annotations

from typing import Any, Iterable

from llm.prompts.models import (
    ContextBlock,
    FewShotExample,
    PromptRole,
    PromptVersion,
    RenderedPrompt,
)
from llm.prompts.template import PromptTemplate


class PromptBuilder:
    """Fluent builder that composes a full prompt.

    Order of assembly (system / developer messages):
        1. System prompt
        2. Developer prompt (guardrails, format rules)
        3. Injected context (retrieval-augmented blocks)
        4. Few-shot examples (as alternating user/assistant messages)
        5. User prompt
    """

    def __init__(
        self,
        *,
        template_id: str | None = None,
        version: str | None = None,
    ) -> None:
        self._system: str | None = None
        self._developer: str | None = None
        self._user: str | None = None
        self._contexts: list[ContextBlock] = []
        self._examples: list[FewShotExample] = []
        self._variables: dict[str, Any] = {}
        self._template_id = template_id
        self._version = version

    # --------------------------------------------------------------- accessors
    def system(self, text: str) -> "PromptBuilder":
        self._system = text
        return self

    def developer(self, text: str) -> "PromptBuilder":
        self._developer = text
        return self

    def user(self, text: str) -> "PromptBuilder":
        self._user = text
        return self

    def add_context(self, content: str, *, source: str | None = None,
                    score: float | None = None, **metadata: Any) -> "PromptBuilder":
        self._contexts.append(ContextBlock(
            content=content, source=source, score=score, metadata=metadata,
        ))
        return self

    def add_contexts(self, blocks: Iterable[ContextBlock]) -> "PromptBuilder":
        self._contexts.extend(blocks)
        return self

    def add_example(self, user: str, assistant: str, *, name: str | None = None,
                    tags: list[str] | None = None) -> "PromptBuilder":
        self._examples.append(FewShotExample(
            user=user, assistant=assistant, name=name, tags=tags or [],
        ))
        return self

    def add_examples(self, examples: Iterable[FewShotExample]) -> "PromptBuilder":
        self._examples.extend(examples)
        return self

    def set_variables(self, **variables: Any) -> "PromptBuilder":
        self._variables.update(variables)
        return self

    # --------------------------------------------------------- version loading
    def from_version(self, version: PromptVersion) -> "PromptBuilder":
        self._template_id = version.template_id
        self._version = version.version
        if version.system:
            self._system = version.system
        if version.developer:
            self._developer = version.developer
        if version.user:
            self._user = version.user
        # Version-provided defaults do not override caller-supplied variables.
        for k, v in version.variables.items():
            self._variables.setdefault(k, v)
        return self

    # ------------------------------------------------------------------ build
    def build(self, *, strict: bool = True) -> RenderedPrompt:
        variables = dict(self._variables)

        system_txt = self._render(self._system, variables, strict=strict)
        developer_txt = self._render(self._developer, variables, strict=strict)
        user_txt = self._render(self._user, variables, strict=strict)

        # ---- Assemble system-side content ----
        system_parts: list[str] = []
        if system_txt:
            system_parts.append(system_txt.strip())
        if developer_txt:
            system_parts.append("## Developer Instructions\n" + developer_txt.strip())
        if self._contexts:
            system_parts.append(self._render_contexts())

        messages: list[dict[str, str]] = []
        if system_parts:
            messages.append({
                "role": PromptRole.SYSTEM.value,
                "content": "\n\n".join(system_parts),
            })

        # ---- Few-shot examples as alternating turns ----
        for ex in self._examples:
            ex_user = self._render(ex.user, variables, strict=strict) or ""
            ex_ass = self._render(ex.assistant, variables, strict=strict) or ""
            messages.append({"role": PromptRole.USER.value, "content": ex_user})
            messages.append({"role": PromptRole.ASSISTANT.value, "content": ex_ass})

        # ---- Final user turn ----
        if user_txt:
            messages.append({"role": PromptRole.USER.value, "content": user_txt.strip()})

        markdown = self._to_markdown(system_txt, developer_txt, user_txt)

        return RenderedPrompt(
            messages=messages,
            markdown=markdown,
            variables=variables,
            template_id=self._template_id,
            version=self._version,
        )

    # ------------------------------------------------------------- internals
    @staticmethod
    def _render(text: str | None, variables: dict[str, Any], *, strict: bool) -> str | None:
        if text is None:
            return None
        return PromptTemplate(text).render(variables, strict=strict)

    def _render_contexts(self) -> str:
        lines = ["## Context"]
        for i, c in enumerate(self._contexts, start=1):
            header = f"### [{i}] {c.source}" if c.source else f"### [{i}]"
            if c.score is not None:
                header += f"  _(score={c.score:.3f})_"
            lines.append(header)
            lines.append(c.content.strip())
        return "\n\n".join(lines)

    def _to_markdown(self, system: str | None, developer: str | None,
                     user: str | None) -> str:
        parts: list[str] = []
        if self._template_id or self._version:
            meta = " · ".join(x for x in [
                f"template=`{self._template_id}`" if self._template_id else None,
                f"version=`{self._version}`" if self._version else None,
            ] if x)
            parts.append(f"<!-- {meta} -->")
        if system:
            parts.append(f"# System\n\n{system.strip()}")
        if developer:
            parts.append(f"# Developer\n\n{developer.strip()}")
        if self._contexts:
            parts.append(self._render_contexts())
        if self._examples:
            parts.append("# Few-shot Examples")
            for i, ex in enumerate(self._examples, start=1):
                title = ex.name or f"Example {i}"
                parts.append(
                    f"## {title}\n\n**User:**\n\n{ex.user.strip()}"
                    f"\n\n**Assistant:**\n\n{ex.assistant.strip()}"
                )
        if user:
            parts.append(f"# User\n\n{user.strip()}")
        return "\n\n".join(parts)
