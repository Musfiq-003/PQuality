"""Python language parser using the standard-library `ast` module."""
from __future__ import annotations

import ast
from pathlib import Path

from engines.ast_parser.models import (
    ClassInfo,
    Decorator,
    FunctionInfo,
    ImportSymbol,
    ModuleInfo,
    Parameter,
    SourceLocation,
)
from engines.ast_parser.plugin import LanguageParser


class PythonParser(LanguageParser):
    language = "python"
    extensions = (".py", ".pyi")

    def parse(self, path: Path, *, root: Path) -> ModuleInfo:
        rel = path.relative_to(root).as_posix()
        module_name = _module_name(path, root)
        info = ModuleInfo(path=rel, module=module_name, language=self.language)

        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=str(path))
        except (OSError, SyntaxError) as exc:
            info.errors.append(f"{type(exc).__name__}: {exc}")
            return info

        info.docstring = ast.get_docstring(tree)

        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    info.imports.append(
                        ImportSymbol(
                            module=alias.name,
                            alias=alias.asname,
                            location=_loc(rel, node),
                        )
                    )
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                for alias in node.names:
                    info.imports.append(
                        ImportSymbol(
                            module=base,
                            name=alias.name,
                            alias=alias.asname,
                            is_relative=(node.level or 0) > 0,
                            level=node.level or 0,
                            location=_loc(rel, node),
                        )
                    )

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                info.functions.append(
                    _build_function(node, rel, qualifier=module_name, is_method=False)
                )
            elif isinstance(node, ast.ClassDef):
                info.classes.append(_build_class(node, rel, qualifier=module_name))

        return info


def _module_name(path: Path, root: Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else path.stem


def _loc(file: str, node: ast.AST) -> SourceLocation:
    return SourceLocation(
        file=file,
        start_line=getattr(node, "lineno", 1),
        end_line=getattr(node, "end_lineno", None),
        start_col=getattr(node, "col_offset", None),
        end_col=getattr(node, "end_col_offset", None),
    )


def _unparse(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:  # noqa: BLE001 - old python versions or unusual nodes
        return None


def _build_decorators(nodes: list[ast.expr], file: str) -> list[Decorator]:
    out: list[Decorator] = []
    for dec in nodes:
        if isinstance(dec, ast.Call):
            name = _unparse(dec.func) or ""
            args = [_unparse(a) or "" for a in dec.args]
            out.append(Decorator(name=name, arguments=args, location=_loc(file, dec)))
        else:
            out.append(Decorator(name=_unparse(dec) or "", location=_loc(file, dec)))
    return out


def _build_parameters(args: ast.arguments) -> list[Parameter]:
    params: list[Parameter] = []

    def _add(arg: ast.arg, kind: str, default: ast.expr | None = None) -> None:
        params.append(
            Parameter(
                name=arg.arg,
                annotation=_unparse(arg.annotation),
                default=_unparse(default),
                kind=kind,  # type: ignore[arg-type]
            )
        )

    pos_only = list(args.posonlyargs or [])
    pos = list(args.args or [])
    all_positional = pos_only + pos
    defaults = list(args.defaults or [])
    pad = [None] * (len(all_positional) - len(defaults))
    positional_defaults = pad + defaults

    for arg, default in zip(pos_only, positional_defaults[: len(pos_only)]):
        _add(arg, "positional_only", default)
    for arg, default in zip(pos, positional_defaults[len(pos_only):]):
        _add(arg, "positional", default)

    if args.vararg:
        _add(args.vararg, "vararg")

    for arg, default in zip(args.kwonlyargs or [], args.kw_defaults or []):
        _add(arg, "keyword_only", default)

    if args.kwarg:
        _add(args.kwarg, "kwarg")

    return params


def _build_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    file: str,
    *,
    qualifier: str,
    is_method: bool,
) -> FunctionInfo:
    decorators = _build_decorators(node.decorator_list, file)
    dec_names = {d.name.split(".")[-1] for d in decorators}
    return FunctionInfo(
        qualified_name=f"{qualifier}.{node.name}" if qualifier else node.name,
        name=node.name,
        parameters=_build_parameters(node.args),
        returns=_unparse(node.returns),
        decorators=decorators,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        is_method=is_method,
        is_static="staticmethod" in dec_names,
        is_classmethod="classmethod" in dec_names,
        docstring=ast.get_docstring(node),
        location=_loc(file, node),
        calls=_extract_calls(node),
    )


def _build_class(node: ast.ClassDef, file: str, *, qualifier: str) -> ClassInfo:
    qname = f"{qualifier}.{node.name}" if qualifier else node.name
    methods: list[FunctionInfo] = []
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(_build_function(child, file, qualifier=qname, is_method=True))
    return ClassInfo(
        qualified_name=qname,
        name=node.name,
        bases=[_unparse(b) or "" for b in node.bases],
        decorators=_build_decorators(node.decorator_list, file),
        methods=methods,
        docstring=ast.get_docstring(node),
        location=_loc(file, node),
    )


def _extract_calls(func: ast.AST) -> list[str]:
    calls: list[str] = []
    for sub in ast.walk(func):
        if isinstance(sub, ast.Call):
            name = _unparse(sub.func)
            if name:
                calls.append(name)
    # de-duplicate preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for c in calls:
        if c not in seen:
            seen.add(c)
            unique.append(c)
    return unique
