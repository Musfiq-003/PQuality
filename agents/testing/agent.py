"""`TestingAgent` — an `agents.framework.Agent` for the QA loop."""
from __future__ import annotations

from typing import Any

from agents.framework import (
    Agent,
    AgentConfig,
    AgentContext,
    Executor,
    HealthStatus,
    RetryPolicy,
)
from agents.testing.analyzer import FailureAnalyzer
from agents.testing.generator import TestGenerator
from agents.testing.models import (
    ReportFormat,
    TestingReport,
    TestingTask,
    TestingTaskKind,
    TestRunResult,
)
from agents.testing.reporter import Reporter
from agents.testing.runner import PytestRunner
from agents.testing.store import InMemoryResultStore, ResultStore
from llm.gateway import LLMGateway


class _TestingExecutor(Executor):
    def __init__(self, agent_ref: "TestingAgent") -> None:
        self._agent = agent_ref

    async def execute(self, ctx: AgentContext) -> Any:
        payload = ctx.task.input
        task = payload if isinstance(payload, TestingTask) \
            else TestingTask.model_validate(payload or {})

        ctx.logger.info("testing.task", kind=task.kind.value)
        agent = self._agent
        if task.kind is TestingTaskKind.RUN:
            result = await agent.runner.run(task)
            await agent.store.save_run(ctx.task.id, result)
            report = agent.reporter.render(result, format=task.report_format,
                                           run_id=ctx.task.id)
            await agent.store.save_report(ctx.task.id, report)
            await ctx.remember(f"run:{ctx.task.id}", result.model_dump(mode="json"),
                               "test_run")
            return {"run": result, "report": report}

        if task.kind is TestingTaskKind.GENERATE:
            if not task.source_path or not agent.generator:
                raise ValueError("source_path and an LLM gateway are required")
            code, path = await agent.generator.generate(
                source_path=task.source_path,
                framework=task.framework,
                style=task.style,
                output_path=task.output_path,
            )
            from agents.testing.models import GeneratedTest
            generated = GeneratedTest(
                source_path=task.source_path,
                output_path=path,
                framework=task.framework,
                style=task.style,
                code=code,
                model=getattr(agent.generator, "model", None),
            )
            await agent.store.save_generated(ctx.task.id, generated)
            return {"generated": generated.model_dump(mode="json")}

        if task.kind is TestingTaskKind.ANALYZE:
            if not agent.analyzer:
                raise ValueError("analyzer is not configured")
            failures = task.failures
            if not failures:
                last = await ctx.recall(f"run:{ctx.task.id}")
                failures = [f for f in (last or {}).get("failures", [])]
            analyses = await agent.analyzer.analyze(failures)
            await agent.store.save_analyses(ctx.task.id, analyses)
            return {"analyses": [a.model_dump() for a in analyses]}


        if task.kind is TestingTaskKind.REPORT:
            if task.run_result is None:
                raise ValueError("run_result is required for REPORT tasks")
            report: TestingReport = agent.reporter.render(
                task.run_result, format=task.report_format, run_id=ctx.task.id,
            )
            await agent.store.save_report(ctx.task.id, report)
            return {"report": report}

        raise ValueError(f"Unknown testing task kind: {task.kind}")


class TestingAgent(Agent):
    """Agent specialized for the pytest QA loop."""

    def __init__(
        self,
        config: AgentConfig,
        *,
        runner: PytestRunner | None = None,
        generator: TestGenerator | None = None,
        analyzer: FailureAnalyzer | None = None,
        reporter: Reporter | None = None,
        store: ResultStore | None = None,
        **agent_kwargs: Any,
    ) -> None:
        self.runner = runner or PytestRunner()
        self.generator = generator
        self.analyzer = analyzer
        self.reporter = reporter or Reporter()
        self.store = store or InMemoryResultStore()
        super().__init__(config, executor=_TestingExecutor(self), **agent_kwargs)
        self._register_health_checks()

    def _register_health_checks(self) -> None:
        import importlib.util

        async def pytest_available() -> tuple[HealthStatus, str]:
            found = importlib.util.find_spec("pytest") is not None
            return (
                (HealthStatus.HEALTHY, "pytest importable") if found
                else (HealthStatus.UNHEALTHY, "pytest not installed")
            )

        async def xdist_available() -> tuple[HealthStatus, str]:
            found = importlib.util.find_spec("xdist") is not None
            return (
                (HealthStatus.HEALTHY, "pytest-xdist ready") if found
                else (HealthStatus.DEGRADED, "pytest-xdist missing (no parallelism)")
            )

        self.health.register("pytest", pytest_available)
        self.health.register("xdist", xdist_available)


def build_testing_agent(
    *,
    gateway: LLMGateway | None = None,
    llm_client: Any | None = None,
    store: ResultStore | None = None,
    name: str = "testing-agent",
    timeout_s: float | None = 900.0,
    retry: RetryPolicy | None = None,
    use_local_first_llm: bool = True,
) -> TestingAgent:
    """Convenience factory wiring runner/generator/analyzer/reporter/store.

    By default builds a local-first LLM client (Ollama Qwen2.5-Coder) with
    OpenRouter fallback. Pass ``llm_client`` to override, ``gateway`` to
    reuse an existing gateway, or ``use_local_first_llm=False`` to use
    the raw gateway directly.
    """
    client = llm_client
    if client is None and use_local_first_llm:
        from agents.testing.llm import build_testing_llm
        client = build_testing_llm(gateway)
    elif client is None:
        client = gateway

    return TestingAgent(
        AgentConfig(
            name=name,
            description="Runs pytest, generates tests, analyzes failures, "
                        "and stores reports.",
            timeout_s=timeout_s,
            retry=retry or RetryPolicy(max_attempts=1),
        ),
        runner=PytestRunner(),
        generator=TestGenerator(client) if client else None,
        analyzer=FailureAnalyzer(client),
        reporter=Reporter(),
        store=store or InMemoryResultStore(),
    )

