"""Language detection by file extension."""
from __future__ import annotations

from collections import defaultdict

from engines.scanner.models import LanguageStat
from engines.scanner.plugin import ScanContext, ScannerPlugin

EXTENSION_LANGUAGE: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".swift": "Swift",
    ".m": "Objective-C",
    ".scala": "Scala",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".md": "Markdown",
    ".json": "JSON",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".toml": "TOML",
    ".xml": "XML",
    ".dockerfile": "Dockerfile",
}


class LanguageDetector(ScannerPlugin):
    name = "languages"
    order = 10

    def run(self, ctx: ScanContext) -> None:
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for path in ctx.files:
            lang = EXTENSION_LANGUAGE.get(path.suffix.lower())
            if not lang and path.name.lower() == "dockerfile":
                lang = "Dockerfile"
            if not lang:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            counts[lang][0] += 1
            counts[lang][1] += size
        ctx.result.languages = sorted(
            (LanguageStat(language=k, files=v[0], bytes=v[1]) for k, v in counts.items()),
            key=lambda s: (-s.bytes, s.language),
        )
