"""Initialize a new project workspace."""
from __future__ import annotations

from pathlib import Path

import typer

from app.core.context import CLIContext

app = typer.Typer(help="Initialize a project workspace")

DEFAULT_CONFIG = """# qp project configuration
[project]
name = "{name}"
version = "0.1.0"

[scan]
paths = ["."]
exclude = [".git", ".venv", "node_modules", "dist", "build"]

[analyze]
engines = ["quality", "security", "performance"]
"""


@app.callback(invoke_without_command=True)
def init(
    ctx: typer.Context,
    path: Path = typer.Argument(Path("."), help="Target directory"),
    name: str = typer.Option(None, "--name", "-n", help="Project name"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing config"),
) -> None:
    """Create a qp.toml in the target directory."""
    cli: CLIContext = ctx.obj
    path = path.resolve()
    path.mkdir(parents=True, exist_ok=True)
    config_file = path / "qp.toml"
    project_name = name or path.name

    if config_file.exists() and not force:
        cli.error(f"{config_file} already exists (use --force to overwrite)")
        raise typer.Exit(code=1)

    config_file.write_text(DEFAULT_CONFIG.format(name=project_name))
    cli.emit(
        {"initialized": True, "path": str(path), "config": str(config_file), "name": project_name},
        renderable=f"[green]Initialized[/green] project [bold]{project_name}[/bold] at {path}",
    )
