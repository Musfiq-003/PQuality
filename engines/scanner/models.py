"""Structured result types for the project scanner.

All models are Pydantic — `.model_dump(mode='json')` produces the wire format.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScannerModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class FileMetadata(ScannerModel):
    path: str = Field(..., description="Path relative to the scan root")
    size_bytes: int
    modified_at: datetime
    is_binary: bool = False
    language: str | None = None
    sha256: str | None = None


class DirectoryNode(ScannerModel):
    name: str
    path: str
    kind: Literal["dir", "file"]
    size_bytes: int = 0
    children: list["DirectoryNode"] = Field(default_factory=list)


class LanguageStat(ScannerModel):
    language: str
    files: int
    bytes: int


class Framework(ScannerModel):
    name: str
    version: str | None = None
    confidence: float = 1.0
    evidence: list[str] = Field(default_factory=list)


class Dependency(ScannerModel):
    name: str
    version: str | None = None
    ecosystem: str  # pypi, npm, cargo, go, maven, ...
    scope: Literal["runtime", "dev", "peer", "optional"] = "runtime"
    source_file: str | None = None


class GitInfo(ScannerModel):
    is_repo: bool
    root: str | None = None
    branch: str | None = None
    commit: str | None = None
    remote: str | None = None
    dirty: bool | None = None


class ProjectInfo(ScannerModel):
    name: str
    root: str
    detected_at: datetime


class PluginDiagnostic(ScannerModel):
    plugin: str
    status: Literal["ok", "skipped", "error"]
    duration_ms: float
    message: str | None = None


class ScanResult(ScannerModel):
    project: ProjectInfo
    languages: list[LanguageStat] = Field(default_factory=list)
    frameworks: list[Framework] = Field(default_factory=list)
    dependencies: list[Dependency] = Field(default_factory=list)
    git: GitInfo | None = None
    tree: DirectoryNode | None = None
    files: list[FileMetadata] = Field(default_factory=list)
    diagnostics: list[PluginDiagnostic] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)


DirectoryNode.model_rebuild()
