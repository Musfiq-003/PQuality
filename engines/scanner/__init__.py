"""Project Scanner engine.

Discovers projects and returns a structured `ScanResult` via a
pluggable detector architecture.
"""
from __future__ import annotations

from engines.scanner.models import (
    Dependency,
    DirectoryNode,
    FileMetadata,
    Framework,
    GitInfo,
    LanguageStat,
    PluginDiagnostic,
    ProjectInfo,
    ScanResult,
)
from engines.scanner.plugin import (
    ScanContext,
    ScannerPlugin,
    ScannerPluginRegistry,
)
from engines.scanner.scanner import ProjectScanner

__all__ = [
    "Dependency",
    "DirectoryNode",
    "FileMetadata",
    "Framework",
    "GitInfo",
    "LanguageStat",
    "PluginDiagnostic",
    "ProjectInfo",
    "ProjectScanner",
    "ScanContext",
    "ScanResult",
    "ScannerPlugin",
    "ScannerPluginRegistry",
]
