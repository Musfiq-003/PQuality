"""Structured AST models. `.model_dump(mode='json')` produces wire format."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ASTModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class SourceLocation(ASTModel):
    file: str
    start_line: int
    end_line: int | None = None
    start_col: int | None = None
    end_col: int | None = None


class Parameter(ASTModel):
    name: str
    annotation: str | None = None
    default: str | None = None
    kind: Literal["positional", "keyword", "vararg", "kwarg", "positional_only", "keyword_only"] = (
        "positional"
    )


class Decorator(ASTModel):
    name: str
    arguments: list[str] = Field(default_factory=list)
    location: SourceLocation | None = None


class ImportSymbol(ASTModel):
    module: str
    name: str | None = None  # None for `import module`
    alias: str | None = None
    is_relative: bool = False
    level: int = 0
    location: SourceLocation


class FunctionInfo(ASTModel):
    qualified_name: str
    name: str
    parameters: list[Parameter] = Field(default_factory=list)
    returns: str | None = None
    decorators: list[Decorator] = Field(default_factory=list)
    is_async: bool = False
    is_method: bool = False
    is_static: bool = False
    is_classmethod: bool = False
    docstring: str | None = None
    location: SourceLocation
    calls: list[str] = Field(default_factory=list)


class ClassInfo(ASTModel):
    qualified_name: str
    name: str
    bases: list[str] = Field(default_factory=list)
    decorators: list[Decorator] = Field(default_factory=list)
    methods: list[FunctionInfo] = Field(default_factory=list)
    docstring: str | None = None
    location: SourceLocation


class ModuleInfo(ASTModel):
    path: str
    module: str
    language: str
    docstring: str | None = None
    imports: list[ImportSymbol] = Field(default_factory=list)
    functions: list[FunctionInfo] = Field(default_factory=list)
    classes: list[ClassInfo] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class CallEdge(ASTModel):
    caller: str
    callee: str
    file: str
    line: int


class DependencyEdge(ASTModel):
    source_module: str
    target_module: str
    kind: Literal["import", "from_import"] = "import"
    file: str
    line: int


class Graph(ASTModel):
    nodes: list[str] = Field(default_factory=list)
    edges: list[dict] = Field(default_factory=list)


class ParseResult(ASTModel):
    root: str
    modules: list[ModuleInfo] = Field(default_factory=list)
    call_graph: Graph = Field(default_factory=Graph)
    dependency_graph: Graph = Field(default_factory=Graph)
    stats: dict[str, int] = Field(default_factory=dict)
    diagnostics: list[str] = Field(default_factory=list)
