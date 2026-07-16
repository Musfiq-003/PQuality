"""Built-in scanner detectors."""
from __future__ import annotations

from engines.scanner.detectors.dependencies import DependencyDetector
from engines.scanner.detectors.files import FileMetadataDetector
from engines.scanner.detectors.frameworks import FrameworkDetector
from engines.scanner.detectors.git import GitDetector
from engines.scanner.detectors.languages import LanguageDetector
from engines.scanner.detectors.tree import DirectoryTreeDetector

BUILTIN_DETECTORS = (
    LanguageDetector,
    FrameworkDetector,
    DependencyDetector,
    GitDetector,
    DirectoryTreeDetector,
    FileMetadataDetector,
)

__all__ = ["BUILTIN_DETECTORS"]
