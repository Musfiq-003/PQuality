"""Generic Agent Framework.

Every `Agent` composes:

    Task -> Context + Memory -> Executor -> Result
              ^                     |
              |                     v
        EventListener <-------- Logger / HealthCheck
                                   Retry + Timeout

The framework is plugin-driven: register `AgentPlugin`s to add tools,
memory backends, listeners, or executor middleware without editing the
core.
"""
from __future__ import annotations

from agents.framework.agent import Agent
from agents.framework.aggregator import AggregatedRun, ResultAggregator
from agents.framework.context import AgentContext
from agents.framework.events import AgentEvent, EventBus, EventListener, EventType
from agents.framework.executor import Executor, ExecutorMiddleware
from agents.framework.health import HealthCheck, HealthReport, HealthStatus
from agents.framework.logger import AgentLogger
from agents.framework.memory import (
    BufferMemory,
    Memory,
    MemoryItem,
    NullMemory,
)
from agents.framework.models import (
    AgentConfig,
    AgentResult,
    AgentStatus,
    RetryPolicy,
    Task,
    TaskStatus,
)
from agents.framework.orchestrator import MultiAgentOrchestrator
from agents.framework.plugin import AgentPlugin, PluginRegistry
from agents.framework.registry import AgentRegistry


def build_default_registry(**agents_kwargs) -> AgentRegistry:
    """Register the eight built-in agents on a fresh :class:`AgentRegistry`.

    Individual agent factories can be overridden via keyword args
    (for example ``testing=my_testing_agent``). Missing optional deps
    (e.g. no LLM gateway) are tolerated: the corresponding agent is
    simply left unregistered.
    """
    reg = AgentRegistry()

    from agents.project import build_project_agent
    from agents.documentation import build_documentation_agent
    from agents.review import build_review_agent
    from agents.report import build_report_agent

    factories: dict[str, tuple[str, callable]] = {
        "project":       ("project",       build_project_agent),
        "documentation": ("documentation", build_documentation_agent),
        "review":        ("review",        build_review_agent),
        "report":        ("report",        build_report_agent),
    }

    # Optional agents (depend on additional modules).
    try:
        from agents.testing import build_testing_agent
        factories["testing"] = ("testing", build_testing_agent)
    except Exception:
        pass
    try:
        from agents.coverage import build_coverage_agent
        factories["coverage"] = ("coverage", build_coverage_agent)
    except Exception:
        pass
    try:
        from agents.security import build_security_agent
        factories["security"] = ("security", build_security_agent)
    except Exception:
        pass
    try:
        from agents.performance import build_performance_agent
        factories["performance"] = ("performance", build_performance_agent)
    except Exception:
        pass

    for key, (tag, factory) in factories.items():
        override = agents_kwargs.get(key)
        try:
            agent = override if override is not None else factory()
        except Exception:
            continue
        reg.register(agent, tags=[tag])
    return reg


__all__ = [
    "Agent",
    "AgentConfig",
    "AgentContext",
    "AgentEvent",
    "AgentLogger",
    "AgentPlugin",
    "AgentRegistry",
    "AgentResult",
    "AgentStatus",
    "AggregatedRun",
    "BufferMemory",
    "EventBus",
    "EventListener",
    "EventType",
    "Executor",
    "ExecutorMiddleware",
    "HealthCheck",
    "HealthReport",
    "HealthStatus",
    "Memory",
    "MemoryItem",
    "MultiAgentOrchestrator",
    "NullMemory",
    "PluginRegistry",
    "ResultAggregator",
    "RetryPolicy",
    "Task",
    "TaskStatus",
    "build_default_registry",
]

