"""Manage installed CLI plugins."""
from __future__ import annotations

import typer
from rich.table import Table

from app.core.context import CLIContext
from app.core.plugins import discover_plugins

app = typer.Typer(help="Manage CLI plugins")


@app.command("list")
def list_plugins(ctx: typer.Context) -> None:
    """List discovered plugins (entry-point group: qp.plugins)."""
    cli: CLIContext = ctx.obj
    plugins = discover_plugins()

    if cli.is_json:
        cli.emit([{"name": p.name, "module": p.module, "ok": p.ok} for p in plugins])
        return

    if not plugins:
        cli.warn("No plugins installed.")
        return

    table = Table(title="Installed plugins")
    table.add_column("Name", style="cyan")
    table.add_column("Entry point", style="green")
    for p in plugins:
        table.add_row(p.name, p.module)
    cli.console.print(table)


@app.command("info")
def info(ctx: typer.Context, name: str = typer.Argument(...)) -> None:
    cli: CLIContext = ctx.obj
    match = next((p for p in discover_plugins() if p.name == name), None)
    if not match:
        cli.error(f"plugin not found: {name}")
        raise typer.Exit(code=1)
    cli.emit(
        {"name": match.name, "module": match.module, "ok": match.ok},
        renderable=f"[bold]{match.name}[/bold] -> {match.module}",
    )
