"""Document parsers.

Ships with plain-text and Markdown parsers. Register additional parsers
(PDF, HTML, DOCX, …) by MIME type via `ParserRegistry.register()`.
"""
from __future__ import annotations

from typing import Protocol

from engines.rag.models import Document


class DocumentParser(Protocol):
    mime_types: tuple[str, ...]

    def parse(self, raw: bytes | str, *, source: str, doc_id: str,
              mime_type: str, metadata: dict | None = None) -> Document: ...


class TextParser:
    mime_types = ("text/plain",)

    def parse(self, raw: bytes | str, *, source: str, doc_id: str,
              mime_type: str = "text/plain", metadata: dict | None = None) -> Document:
        text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
        return Document(
            id=doc_id, source=source, text=text,
            mime_type=mime_type, metadata=metadata or {},
        )


class MarkdownParser(TextParser):
    mime_types = ("text/markdown", "text/x-markdown")

    def parse(self, raw, *, source, doc_id, mime_type="text/markdown", metadata=None):
        doc = super().parse(raw, source=source, doc_id=doc_id,
                            mime_type=mime_type, metadata=metadata)
        # Best-effort title extraction from first H1.
        for line in doc.text.splitlines():
            if line.startswith("# "):
                doc.metadata.setdefault("title", line[2:].strip())
                break
        return doc


class ParserRegistry:
    """Dispatches raw payloads to a parser by MIME type."""

    def __init__(self) -> None:
        self._by_mime: dict[str, DocumentParser] = {}
        for p in (TextParser(), MarkdownParser()):
            self.register(p)

    def register(self, parser: DocumentParser) -> None:
        for mt in parser.mime_types:
            self._by_mime[mt] = parser

    def parse(self, raw: bytes | str, *, source: str, doc_id: str,
              mime_type: str = "text/plain",
              metadata: dict | None = None) -> Document:
        parser = self._by_mime.get(mime_type, TextParser())
        return parser.parse(raw, source=source, doc_id=doc_id,
                            mime_type=mime_type, metadata=metadata)
