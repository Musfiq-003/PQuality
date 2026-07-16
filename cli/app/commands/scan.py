"""Scan a project tree with the ProjectScanner engine."""
from __future__ import annotations

from pathlib import Path

import typer
from rich.table import Table
from rich.tree import Tree

from app.core.context import CLIContext
from app.core.progress import make_spinner
from engines.scanner import DirectoryNode, ProjectScanner

app = typer.Typer(help="Scan a project tree")


@app.callback(invoke_without_command=True)
def scan(
    ctx: typer.Context,
    path: Path = typer.Argument(Path("."), help="Directory to scan"),
    hash_files: bool = typer.Option(False, "--hash", help="Compute SHA-256 for each file"),
    max_depth: int = typer.Option(6, "--tree-depth", help="Directory tree depth"),
    max_files: int = typer.Option(5000, "--max-files", help="Max files in metadata output"),
    no_plugins: bool = typer.Option(False, "--no-plugins", help="Skip entry-point plugins"),
) -> None:
    cli: CLIContext = ctx.obj
    root = path.resolve()
    if not root.is_dir():
        cli.error(f"not a directory: {root}")
        raise typer.Exit(code=2)

    scanner = ProjectScanner(load_entry_points=not no_plugins)

    with make_spinner(cli.err_console, f"Scanning {root}"):
        result = scanner.scan(
            root,
            options={
                "hash_files": hash_files,
                "tree_max_depth": max_depth,
                "max_files": max_files,
            },
        )

    if cli.is_json:
        cli.emit(result.model_dump(mode="json"))
        return

    _render(cli, result)


def _render(cli: CLIContext, result) -> None:  # type: ignore[no-untyped-def]
    cli.success(f"Project: {result.project.name}  ({result.project.root})")

    if result.git and result.git.is_repo:
        cli.console.print(
            f"[bold]Git[/bold]: {result.git.branch or '?'} @ "
            f"{(result.git.commit or '')[:8]}  "
            f"{'[yellow](dirty)[/yellow]' if result.git.dirty else ''}"
        )

    if result.languages:
        t = Table(title="Languages")
        t.add_column("Language", style="cyan")
        t.add_column("Files", justify="right")
        t.add_column("Bytes", justify="right", style="green")
        for lang in result.languages[:15]:
            t.add_row(lang.language, str(lang.files), f"{lang.bytes:,}")
        cli.console.print(t)

    if result.frameworks:
        t = Table(title="Frameworks")
        t.add_column("Name", style="cyan")
        t.add_column("Version")
        t.add_column("Evidence", style="dim")
        for fw in result.frameworks:
            t.add_row(fw.name, fw.version or "-", ", ".join(fw.evidence[:3]))
        cli.console.print(t)

    if result.dependencies:
        cli.console.print(f"[bold]Dependencies[/bold]: {len(result.dependencies)}")

    if result.tree:
        cli.console.print(_render_tree(result.tree))

    cli.console.print(
        f"[dim]files scanned: {result.stats.get('file_count', 0)} • "
        f"plugins: {len(result.diagnostics)}[/dim]"
    )


def _render_tree(node: DirectoryNode, parent: Tree | None = None) -> Tree:
    label = f"[bold cyan]{node.name}/[/bold cyan]" if node.kind == "dir" else node.name
    tree = parent.add(label) if parent else Tree(label)
    for child in node.children[:50]:
        _render_tree(child, tree)
    return tree
