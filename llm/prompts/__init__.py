"""Prompt Builder.

Compose structured prompts from system / developer / user parts, with
context injection, few-shot examples, reusable templates, variables,
markdown rendering, and versioning.
"""
from __future__ import annotations

from llm.prompts.builder import PromptBuilder
from llm.prompts.models import (
    ContextBlock,
    FewShotExample,
    PromptRole,
    RenderedPrompt,
    PromptVersion,
)
from llm.prompts.registry import PromptRegistry
from llm.prompts.template import PromptTemplate, TemplateError

__all__ = [
    "ContextBlock",
    "FewShotExample",
    "PromptBuilder",
    "PromptRegistry",
    "PromptRole",
    "PromptTemplate",
    "PromptVersion",
    "RenderedPrompt",
    "TemplateError",
]
