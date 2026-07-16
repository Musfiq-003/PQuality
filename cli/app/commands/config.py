"""View and mutate CLI configuration."""
from __future__ import annotations

import typer
from rich.table import Table

from app.core.config import get_settings
from app.core.context import CLIContext

app = typer.Typer(help="View and mutate CLI configuration")


@app.command("show")
def show(ctx: typer.Context) -> None:
    """Print resolved configuration."""
    cli: CLIContext = ctx.obj
    settings = get_settings()
    data = settings.model_dump(mode="json")
    if cli.is_json:
        cli.emit(data)
        return
    table = Table(title="qp configuration")
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("Value", style="green")
    for k, v in data.items():
        table.add_row(k, str(v))
    cli.console.print(table)


@app.command("get")
def get(ctx: typer.Context, key: str = typer.Argument(...)) -> None:
    cli: CLIContext = ctx.obj
    data = get_settings().model_dump(mode="json")
    if key not in data:
        cli.error(f"unknown key: {key}")
        raise typer.Exit(code=1)
    cli.emit({key: data[key]}, renderable=str(data[key]))


@app.command("path")
def path(ctx: typer.Context) -> None:
    cli: CLIContext = ctx.obj
    p = get_settings().config_path
    cli.emit({"config_path": str(p)}, renderable=str(p))
