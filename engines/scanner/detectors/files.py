"""File metadata collector (size, mtime, language, optional sha256)."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from engines.scanner.detectors.languages import EXTENSION_LANGUAGE
from engines.scanner.models import FileMetadata
from engines.scanner.plugin import ScanContext, ScannerPlugin

BINARY_SNIFF_BYTES = 2048


class FileMetadataDetector(ScannerPlugin):
    name = "files"
    order = 60

    def run(self, ctx: ScanContext) -> None:
        with_hash = bool(ctx.options.get("hash_files", False))
        max_files = int(ctx.options.get("max_files", 5000))
        collected: list[FileMetadata] = []
        for path in ctx.files[:max_files]:
            try:
                stat = path.stat()
            except OSError:
                continue
            lang = EXTENSION_LANGUAGE.get(path.suffix.lower())
            is_binary = _is_binary(path)
            sha = _sha256(path) if with_hash and not is_binary else None
            collected.append(
                FileMetadata(
                    path=path.relative_to(ctx.root).as_posix(),
                    size_bytes=stat.st_size,
                    modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                    is_binary=is_binary,
                    language=lang,
                    sha256=sha,
                )
            )
        ctx.result.files = collected
        ctx.result.stats["file_count"] = len(ctx.files)
        ctx.result.stats["file_count_collected"] = len(collected)


def _is_binary(path) -> bool:
    try:
        with path.open("rb") as f:
            chunk = f.read(BINARY_SNIFF_BYTES)
    except OSError:
        return False
    if b"\x00" in chunk:
        return True
    try:
        chunk.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def _sha256(path) -> str | None:
    try:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None
