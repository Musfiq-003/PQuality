"""Open or serve the dashboard UI."""
from __future__ import annotations

import typer

from app.core.context import CLIContext

app = typer.Typer(help="Dashboard controls")


@app.command("open")
def open_dashboard(ctx: typer.Context) -> None:
    """Print the dashboard URL."""
    cli: CLIContext = ctx.obj
    url = "http://localhost:5173"
    cli.emit({"url": url}, renderable=f"Dashboard: [link={url}]{url}[/link]")


@app.command("status")
def status(ctx: typer.Context) -> None:
    cli: CLIContext = ctx.obj
    cli.emit({"status": "unknown"}, renderable="[yellow]dashboard status not implemented[/yellow]")
