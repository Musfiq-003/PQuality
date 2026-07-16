"""qp CLI entrypoint (Typer + Rich)."""
from __future__ import annotations

import typer
from rich.traceback import install as install_rich_tracebacks

from app.commands import analyze, config, dashboard, doctor, init, jobs, plugin, scan, test
from app.core.config import get_settings
from app.core.context import CLIContext, OutputFormat
from app.core.plugins import load_plugins

install_rich_tracebacks(show_locals=False)

app = typer.Typer(
    name="qp",
    help="AI Software Quality Platform CLI",
    no_args_is_help=True,
    rich_markup_mode="rich",
    context_settings={"help_option_names": ["-h", "--help"]},
)

# Register built-in commands.
app.add_typer(init.app, name="init", help="Initialize a project workspace")
app.add_typer(scan.app, name="scan", help="Scan a project tree")
app.add_typer(analyze.app, name="analyze", help="Run analysis engines")
app.add_typer(jobs.app, name="jobs", help="Inspect analysis jobs")
app.add_typer(test.app, name="test", help="Run test suites")
app.add_typer(dashboard.app, name="dashboard", help="Dashboard controls")
app.add_typer(config.app, name="config", help="View and mutate configuration")
app.add_typer(doctor.app, name="doctor", help="Diagnostic checks")
app.add_typer(plugin.app, name="plugin", help="Manage CLI plugins")


def _version_callback(value: bool) -> None:
    if value:
        from importlib.metadata import PackageNotFoundError, version

        try:
            v = version("quality-platform-cli")
        except PackageNotFoundError:
            v = "0.1.0"
        typer.echo(f"qp {v}")
        raise typer.Exit()


@app.callback()
def main(
    ctx: typer.Context,
    verbose: int = typer.Option(
        0, "--verbose", "-v", count=True, help="Increase verbosity (-v, -vv)"
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress non-error output"),
    output: OutputFormat = typer.Option(
        OutputFormat.TEXT, "--output", "-o", help="Output format", case_sensitive=False
    ),
    no_color: bool = typer.Option(False, "--no-color", help="Disable ANSI colors"),
    no_plugins: bool = typer.Option(False, "--no-plugins", help="Skip plugin loading"),
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="Show version"
    ),
) -> None:
    """AI Software Quality Platform CLI."""
    ctx.obj = CLIContext(verbose=verbose, quiet=quiet, output=output, no_color=no_color)

    settings = get_settings()
    if settings.plugins_enabled and not no_plugins:
        load_plugins(app)


if __name__ == "__main__":
    app()
