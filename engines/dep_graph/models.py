"""Dependency graph models."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DGModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


EdgeKind = Literal["import", "from_import", "package"]


class GraphNode(DGModel):
    id: str
    kind: Literal["module", "package", "external"] = "module"
    file: str | None = None
    package: str | None = None
    is_external: bool = False


class GraphEdge(DGModel):
    source: str
    target: str
    kind: EdgeKind = "import"
    file: str | None = None
    line: int | None = None
    weight: int = 1


class Cycle(DGModel):
    nodes: list[str]
    length: int
    scope: Literal["module", "package"] = "module"


class PackageDependency(DGModel):
    source: str
    target: str
    weight: int = 1
    is_external: bool = False


class GraphMetrics(DGModel):
    node_count: int = 0
    edge_count: int = 0
    external_node_count: int = 0
    cycle_count: int = 0
    max_in_degree: int = 0
    max_out_degree: int = 0
    fan_in: dict[str, int] = Field(default_factory=dict)
    fan_out: dict[str, int] = Field(default_factory=dict)


class DependencyGraph(DGModel):
    root: str
    generated_at: datetime
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    cycles: list[Cycle] = Field(default_factory=list)
    package_dependencies: list[PackageDependency] = Field(default_factory=list)
    package_cycles: list[Cycle] = Field(default_factory=list)
    metrics: GraphMetrics = Field(default_factory=GraphMetrics)
