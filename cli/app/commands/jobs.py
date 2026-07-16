"""List / inspect analysis jobs via the backend API."""
from __future__ import annotations

import httpx
import typer
from rich.table import Table

from app.core.config import get_settings
from app.core.context import CLIContext

app = typer.Typer(help="Manage analysis jobs")


def _client() -> tuple[httpx.Client, str]:
    settings = get_settings()
    headers = {}
    if settings.api_token:
        headers["Authorization"] = f"Bearer {settings.api_token}"
    return httpx.Client(timeout=settings.request_timeout, headers=headers), \
        settings.api_base_url.rstrip("/")


@app.command("list")
def list_jobs(ctx: typer.Context, limit: int = 20) -> None:
    """List recent jobs."""
    cli: CLIContext = ctx.obj
    client, base = _client()
    with client:
        data = client.get(f"{base}/jobs", params={"limit": limit}).json()

    items = data.get("items", [])
    if cli.is_json:
        cli.emit(items)
        return

    table = Table(title="Analysis Jobs", show_lines=False)
    for col in ("id", "project", "status", "progress", "engines", "created"):
        table.add_column(col)
    for job in items:
        table.add_row(
            str(job["id"])[:8],
            job["project"],
            job["status"],
            f"{job.get('progress', 0.0) * 100:.0f}%",
            ",".join(job.get("engines", [])),
            str(job.get("created_at", ""))[:19],
        )
    cli.console.print(table)


@app.command("show")
def show_job(ctx: typer.Context, job_id: str) -> None:
    """Show a job's executions and results."""
    cli: CLIContext = ctx.obj
    client, base = _client()
    with client:
        detail = client.get(f"{base}/jobs/{job_id}").json()

    if cli.is_json:
        cli.emit(detail)
        return

    cli.console.print(
        f"[bold]{detail['project']}[/bold] — [cyan]{detail['status']}[/cyan] "
        f"({detail.get('progress', 0.0) * 100:.0f}%)"
    )
    exec_table = Table(title="Engines")
    for col in ("engine", "status", "attempts", "duration_ms", "error"):
        exec_table.add_column(col)
    for ex in detail.get("executions", []):
        exec_table.add_row(
            ex["engine"], ex["status"], str(ex["attempts"]),
            f"{ex.get('duration_ms') or 0:.0f}",
            (ex.get("error") or "")[:60],
        )
    cli.console.print(exec_table)

    res_table = Table(title="Results")
    for col in ("engine", "findings", "summary"):
        res_table.add_column(col)
    for r in detail.get("results", []):
        res_table.add_row(r["engine"], str(r["findings_count"]), r["summary"][:80])
    cli.console.print(res_table)


@app.command("report")
def get_report(ctx: typer.Context, job_id: str) -> None:
    """Fetch the generated report pointer for a job."""
    cli: CLIContext = ctx.obj
    client, base = _client()
    with client:
        data = client.get(f"{base}/jobs/{job_id}/report").json()
    cli.emit(data, renderable=f"report {data.get('report_id')}")
