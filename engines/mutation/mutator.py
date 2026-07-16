"""AST-based mutation operators.

Each operator is a small, deterministic function that walks a parsed AST
and yields `(node, mutated_node, operator, description)` tuples. The
`Mutator` applies them one at a time, unparsing the tree to produce the
concrete mutant source.
"""
from __future__ import annotations

import ast
import copy
import hashlib
from pathlib import Path
from typing import Callable, Iterator

from engines.mutation.models import Mutant, MutationOperator

Mutation = tuple[ast.AST, ast.AST, MutationOperator, str]
OperatorFn = Callable[[ast.AST], Iterator[Mutation]]


# ------------------------------------------------------------- op tables
_BINOP_SWAP: dict[type, type] = {
    ast.Add: ast.Sub, ast.Sub: ast.Add,
    ast.Mult: ast.Div, ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mult, ast.Mod: ast.Mult,
}
_CMP_SWAP: dict[type, type] = {
    ast.Lt: ast.GtE, ast.LtE: ast.Gt,
    ast.Gt: ast.LtE, ast.GtE: ast.Lt,
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
}
_BOOL_SWAP: dict[type, type] = {ast.And: ast.Or, ast.Or: ast.And}


def _walk(tree: ast.AST) -> Iterator[ast.AST]:
    yield from ast.walk(tree)


def arithmetic(tree: ast.AST) -> Iterator[Mutation]:
    for node in _walk(tree):
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOP_SWAP:
            new = copy.copy(node)
            new.op = _BINOP_SWAP[type(node.op)]()
            yield node, new, MutationOperator.ARITHMETIC, (
                f"{type(node.op).__name__} → {type(new.op).__name__}"
            )


def comparison(tree: ast.AST) -> Iterator[Mutation]:
    for node in _walk(tree):
        if isinstance(node, ast.Compare):
            for idx, op in enumerate(node.ops):
                if type(op) in _CMP_SWAP:
                    new = copy.deepcopy(node)
                    new.ops[idx] = _CMP_SWAP[type(op)]()
                    yield node, new, MutationOperator.COMPARISON, (
                        f"{type(op).__name__} → {type(new.ops[idx]).__name__}"
                    )


def boolean(tree: ast.AST) -> Iterator[Mutation]:
    for node in _walk(tree):
        if isinstance(node, ast.BoolOp) and type(node.op) in _BOOL_SWAP:
            new = copy.copy(node)
            new.op = _BOOL_SWAP[type(node.op)]()
            yield node, new, MutationOperator.BOOLEAN, (
                f"{type(node.op).__name__} → {type(new.op).__name__}"
            )
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield node, node.operand, MutationOperator.BOOLEAN, "drop `not`"


def constant(tree: ast.AST) -> Iterator[Mutation]:
    for node in _walk(tree):
        if not isinstance(node, ast.Constant):
            continue
        v = node.value
        if isinstance(v, bool):
            yield node, ast.Constant(value=not v), MutationOperator.CONSTANT, (
                f"{v} → {not v}"
            )
        elif isinstance(v, int) and not isinstance(v, bool):
            new_v = 1 if v == 0 else 0
            yield node, ast.Constant(value=new_v), MutationOperator.CONSTANT, (
                f"{v} → {new_v}"
            )
        elif isinstance(v, float):
            new_v = 0.0 if v != 0.0 else 1.0
            yield node, ast.Constant(value=new_v), MutationOperator.CONSTANT, (
                f"{v} → {new_v}"
            )
        elif isinstance(v, str):
            new_v = "MUT" if v != "MUT" else ""
            yield node, ast.Constant(value=new_v), MutationOperator.CONSTANT, (
                "string literal swap"
            )


def return_none(tree: ast.AST) -> Iterator[Mutation]:
    for node in _walk(tree):
        if isinstance(node, ast.Return) and node.value is not None:
            new = ast.Return(value=ast.Constant(value=None))
            yield node, new, MutationOperator.RETURN, "return → return None"


def unary(tree: ast.AST) -> Iterator[Mutation]:
    for node in _walk(tree):
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            yield node, node.operand, MutationOperator.UNARY, "drop unary minus"


MUTATION_OPERATORS: dict[MutationOperator, OperatorFn] = {
    MutationOperator.ARITHMETIC: arithmetic,
    MutationOperator.COMPARISON: comparison,
    MutationOperator.BOOLEAN: boolean,
    MutationOperator.CONSTANT: constant,
    MutationOperator.RETURN: return_none,
    MutationOperator.UNARY: unary,
}


# ------------------------------------------------------------------- driver
class Mutator:
    """Generate mutants for one or more Python source files."""

    def __init__(
        self,
        *,
        operators: list[MutationOperator] | None = None,
        exclude_lines: dict[str, list[int]] | None = None,
    ) -> None:
        self.operators = operators or list(MUTATION_OPERATORS.keys())
        self.exclude_lines = {k: set(v) for k, v in (exclude_lines or {}).items()}

    # ---------------------------------------------------------- generation
    def generate(self, paths: list[str]) -> Iterator[tuple[Mutant, str]]:
        """Yield `(mutant, mutated_source)` pairs for every applicable site."""
        for src_file in self._iter_python_files(paths):
            try:
                source = src_file.read_text(encoding="utf-8")
                tree = ast.parse(source, filename=str(src_file))
            except (OSError, SyntaxError):
                continue

            excluded = self.exclude_lines.get(str(src_file), set())
            for op in self.operators:
                op_fn = MUTATION_OPERATORS[op]
                # Regenerate a fresh tree per mutation so mutations don't compound.
                for original_node, new_node, operator, desc in op_fn(tree):
                    line = getattr(original_node, "lineno", 0)
                    col = getattr(original_node, "col_offset", 0)
                    if line in excluded:
                        continue
                    fresh_tree = ast.parse(source, filename=str(src_file))
                    if not self._apply_at(fresh_tree, line, col, operator, new_node):
                        continue
                    try:
                        mutated_src = ast.unparse(fresh_tree)
                    except Exception:
                        continue
                    mutant_id = _hash(str(src_file), line, col, operator.value, desc)
                    original_snippet = _line(source, line)
                    yield (
                        Mutant(
                            id=mutant_id,
                            file=str(src_file),
                            line=line,
                            col=col,
                            operator=operator,
                            original=original_snippet,
                            mutated=_line(mutated_src, line),
                            description=desc,
                        ),
                        mutated_src,
                    )

    # ----------------------------------------------------------- internals
    @staticmethod
    def _iter_python_files(paths: list[str]) -> Iterator[Path]:
        for raw in paths:
            p = Path(raw)
            if p.is_file() and p.suffix == ".py":
                yield p
            elif p.is_dir():
                for f in sorted(p.rglob("*.py")):
                    if "__pycache__" in f.parts:
                        continue
                    yield f

    @staticmethod
    def _apply_at(
        tree: ast.AST, line: int, col: int,
        operator: MutationOperator, new_node: ast.AST,
    ) -> bool:
        op_fn = MUTATION_OPERATORS[operator]
        for original, replacement, op, _desc in op_fn(tree):
            if (getattr(original, "lineno", None) == line
                    and getattr(original, "col_offset", None) == col
                    and op == operator):
                _replace(tree, original, replacement)
                return True
        return False


def _replace(root: ast.AST, target: ast.AST, replacement: ast.AST) -> None:
    for parent in ast.walk(root):
        for field, value in ast.iter_fields(parent):
            if value is target:
                setattr(parent, field, replacement)
                return
            if isinstance(value, list):
                for i, item in enumerate(value):
                    if item is target:
                        value[i] = replacement
                        return


def _line(src: str, lineno: int) -> str:
    lines = src.splitlines()
    if 1 <= lineno <= len(lines):
        return lines[lineno - 1].strip()
    return ""


def _hash(*parts: str | int) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:12]
