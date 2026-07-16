"""Run test suites (placeholder — no business logic)."""
from __future__ import annotations

from pathlib import Path

import typer

from app.core.context import CLIContext

app = typer.Typer(help="Run test suites")


@app.callback(invoke_without_command=True)
def test(
    ctx: typer.Context,
    path: Path = typer.Argument(Path("."), help="Path containing tests"),
    pattern: str = typer.Option("test_*.py", "--pattern", "-k", help="Test file pattern"),
) -> None:
    cli: CLIContext = ctx.obj
    cli.emit(
        {"path": str(path.resolve()), "pattern": pattern, "status": "not_implemented"},
        renderable="[yellow]test runner not implemented yet[/yellow]",
    )
