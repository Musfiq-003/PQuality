"""Run analysis engines via the backend Workflow Execution System.

Submits an ``AnalysisJob`` to the FastAPI backend, then (optionally)
polls until the job finishes and prints a summary.
"""
from __future__ import annotations

import time
from pathlib import Path

import httpx
import typer

from app.core.config import get_settings
from app.core.context import CLIContext
from app.core.progress import make_progress

app = typer.Typer(help="Run analysis engines")

AVAILABLE_ENGINES = (
    "scanner",
    "ast_parser",
    "static_analysis",
    "security",
    "testing",
    "coverage",
    "mutation",
    "performance",
)


@app.callback(invoke_without_command=True)
def analyze(
    ctx: typer.Context,
    path: Path = typer.Argument(Path("."), help="Path to analyze"),
    engines: list[str] = typer.Option(
        list(AVAILABLE_ENGINES), "--engine", "-e", help="Engines to run"
    ),
    project: str = typer.Option(None, "--project", "-p", help="Project name"),
    wait: bool = typer.Option(True, "--wait/--no-wait", help="Wait for completion"),
    poll_s: float = typer.Option(1.5, "--poll", help="Poll interval (s)"),
) -> None:
    cli: CLIContext = ctx.obj
    invalid = [e for e in engines if e not in AVAILABLE_ENGINES]
    if invalid:
        cli.error(f"unknown engines: {', '.join(invalid)}")
        raise typer.Exit(code=2)

    settings = get_settings()
    base = settings.api_base_url.rstrip("/")
    headers = {}
    if settings.api_token:
        headers["Authorization"] = f"Bearer {settings.api_token}"

    payload = {
        "project": project or path.resolve().name,
        "target_path": str(path.resolve()),
        "engines": engines,
        "options": {},
    }

    try:
        with httpx.Client(timeout=settings.request_timeout, headers=headers) as client:
            resp = client.post(f"{base}/jobs", json=payload)
            resp.raise_for_status()
            job = resp.json()
            job_id = job["id"]
            cli.info(f"submitted job {job_id}")

            if not wait:
                cli.emit(job, renderable=f"[green]queued[/green] {job_id}")
                return

            if not cli.is_json:
                with make_progress(cli.console) as progress:
                    task = progress.add_task("Running analysis", total=100)
                    while True:
                        detail = client.get(f"{base}/jobs/{job_id}").json()
                        progress.update(
                            task,
                            completed=int(detail.get("progress", 0.0) * 100),
                            description=f"[cyan]{detail['status']}[/cyan]",
                        )
                        if detail["status"] in ("succeeded", "failed", "cancelled"):
                            break
                        time.sleep(poll_s)
            else:
                while True:
                    detail = client.get(f"{base}/jobs/{job_id}").json()
                    if detail["status"] in ("succeeded", "failed", "cancelled"):
                        break
                    time.sleep(poll_s)

            cli.emit(
                detail,
                renderable=(
                    f"[green]{detail['status']}[/green] — {len(detail.get('results', []))} results"
                ),
            )
    except httpx.HTTPError as exc:
        cli.error(f"api request failed: {exc}")
        raise typer.Exit(code=1) from exc
