"""AI Model Router.

Chooses the best model (local / cloud / specialized) for a given task
based on task type, complexity, context size, latency budget, and cost
budget. Returns a structured routing decision.
"""
from __future__ import annotations

from llm.router.intelligent import (
    Intent,
    IntelligentRouter,
    IntelligentRoutingInput,
    build_routing_request,
    classify_intent,
    route,
)
from llm.router.models import (
    ModelCandidate,
    ModelKind,
    RoutingDecision,
    RoutingRequest,
    TaskType,
)
from llm.router.registry import ModelRegistry, default_registry
from llm.router.router import ModelRouter, RoutingPolicy

__all__ = [
    "Intent",
    "IntelligentRouter",
    "IntelligentRoutingInput",
    "ModelCandidate",
    "ModelKind",
    "ModelRegistry",
    "ModelRouter",
    "RoutingDecision",
    "RoutingPolicy",
    "RoutingRequest",
    "TaskType",
    "build_routing_request",
    "classify_intent",
    "default_registry",
    "route",
]

