# ============================================================
# Project0 - Chatbot Document Processing Service
#
# File: document_processing_service.py
#
# Purpose:
#     Extract, normalize, and deterministically chunk acquired
#     Chatbot Agent source snapshots.
# ============================================================

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from pathlib import PurePosixPath
import re
import unicodedata
from urllib.parse import urlsplit

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from project0.interfaces.chatbot_interfaces import (
    ChatbotInstanceServiceProtocol,
)
from project0.models.chatbot_models import (
    ChatbotDocumentChunk,
    ChatbotDocumentFormat,
    ChatbotError,
    ChatbotErrorCode,
    ChatbotSourceSnapshot,
    DocumentProcessingFailure,
    DocumentProcessingRequest,
    DocumentProcessingResult,
    DocumentProcessingStatus,
    DocumentProvenanceSpan,
    ProcessedChatbotDocument,
)


@dataclass(frozen=True, slots=True)
class _ExtractedPart:
    text: str
    section: str | None = None
    page_number: int | None = None


class _StructuredHTMLParser(HTMLParser):
    """Extract visible block text and heading provenance from HTML."""

    _BLOCK_TAGS = {"p", "li", "pre", "blockquote"} | {
        f"h{level}"
        for level in range(1, 7)
    }
    _IGNORED_TAGS = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[_ExtractedPart] = []
        self._active_tag: str | None = None
        self._active_text: list[str] = []
        self._current_section: str | None = None
        self._ignored_depth = 0

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        del attrs
        if tag in self._IGNORED_TAGS:
            self._ignored_depth += 1
        elif self._ignored_depth == 0 and tag in self._BLOCK_TAGS:
            self._flush()
            self._active_tag = tag

    def handle_endtag(self, tag: str) -> None:
        if tag in self._IGNORED_TAGS:
            self._ignored_depth = max(0, self._ignored_depth - 1)
        elif self._ignored_depth == 0 and tag == self._active_tag:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._ignored_depth == 0 and self._active_tag is not None:
            self._active_text.append(data)

    def close(self) -> None:
        super().close()
        self._flush()

    def _flush(self) -> None:
        if self._active_tag is None:
            return
        text = " ".join("".join(self._active_text).split())
        tag = self._active_tag
        self._active_tag = None
        self._active_text = []
        if not text:
            return
        if tag.startswith("h"):
            self._current_section = text
            text = f"{'#' * int(tag[1])} {text}"
        elif tag == "li":
            text = f"- {text}"
        self.parts.append(
            _ExtractedPart(text=text, section=self._current_section)
        )


class ChatbotDocumentProcessingService:
    """Process immutable source snapshots into normalized chunks."""

    def __init__(
        self,
        instance_service: ChatbotInstanceServiceProtocol,
    ) -> None:
        self._instance_service = instance_service

    def process(
        self,
        request: DocumentProcessingRequest,
    ) -> DocumentProcessingResult:
        """Extract, normalize, and chunk every supplied snapshot."""

        self._instance_service.get_revision(
            request.instance_id,
            request.revision_id,
        )
        documents: list[ProcessedChatbotDocument] = []
        chunks: list[ChatbotDocumentChunk] = []
        failures: list[DocumentProcessingFailure] = []

        for snapshot in request.snapshots:
            try:
                document = self._process_snapshot(snapshot)
                document_chunks = self._chunk_document(
                    document,
                    request.config.maximum_chunk_characters,
                    request.config.overlap_characters,
                )
            except _UnsupportedFormatError as error:
                failures.append(
                    self._failure(
                        request,
                        snapshot,
                        ChatbotErrorCode.UNSUPPORTED_DOCUMENT_FORMAT,
                        str(error),
                    )
                )
                continue
            except _EmptyDocumentError as error:
                failures.append(
                    self._failure(
                        request,
                        snapshot,
                        ChatbotErrorCode.EMPTY_DOCUMENT,
                        str(error),
                    )
                )
                continue
            except (OSError, UnicodeError, ValueError, PdfReadError) as error:
                failures.append(
                    self._failure(
                        request,
                        snapshot,
                        ChatbotErrorCode.DOCUMENT_EXTRACTION_FAILED,
                        f"Document extraction failed: {error}",
                    )
                )
                continue

            documents.append(document)
            chunks.extend(document_chunks)

        if failures and documents:
            status = DocumentProcessingStatus.PARTIAL
        elif failures:
            status = DocumentProcessingStatus.FAILED
        else:
            status = DocumentProcessingStatus.COMPLETED
        return DocumentProcessingResult(
            request_id=request.request_id,
            instance_id=request.instance_id,
            revision_id=request.revision_id,
            status=status,
            documents=tuple(documents),
            chunks=tuple(chunks),
            failures=tuple(failures),
        )

    def _process_snapshot(
        self,
        snapshot: ChatbotSourceSnapshot,
    ) -> ProcessedChatbotDocument:
        document_format = self._detect_format(snapshot)
        parts = self._extract_parts(snapshot, document_format)
        normalized_text, spans = self._assemble_parts(parts)
        if not normalized_text:
            raise _EmptyDocumentError(
                "Document did not contain extractable text."
            )
        document_id = self._identifier(
            "document",
            snapshot.instance_id,
            snapshot.revision_id,
            snapshot.source_id,
            snapshot.content_sha256,
        )
        return ProcessedChatbotDocument(
            document_id=document_id,
            instance_id=snapshot.instance_id,
            revision_id=snapshot.revision_id,
            source_id=snapshot.source_id,
            source_content_sha256=snapshot.content_sha256,
            document_format=document_format,
            normalized_text=normalized_text,
            normalized_content_sha256=sha256(
                normalized_text.encode("utf-8")
            ).hexdigest(),
            provenance_spans=spans,
        )

    @staticmethod
    def _detect_format(
        snapshot: ChatbotSourceSnapshot,
    ) -> ChatbotDocumentFormat:
        media_type = (snapshot.content_type or "").split(";", 1)[0].strip()
        media_types = {
            "text/markdown": ChatbotDocumentFormat.MARKDOWN,
            "text/plain": ChatbotDocumentFormat.TEXT,
            "text/html": ChatbotDocumentFormat.HTML,
            "application/xhtml+xml": ChatbotDocumentFormat.HTML,
            "application/pdf": ChatbotDocumentFormat.PDF,
        }
        if media_type.casefold() in media_types:
            return media_types[media_type.casefold()]
        path = urlsplit(snapshot.resolved_location).path
        suffix = PurePosixPath(path).suffix.casefold()
        suffixes = {
            ".md": ChatbotDocumentFormat.MARKDOWN,
            ".markdown": ChatbotDocumentFormat.MARKDOWN,
            ".txt": ChatbotDocumentFormat.TEXT,
            ".html": ChatbotDocumentFormat.HTML,
            ".htm": ChatbotDocumentFormat.HTML,
            ".pdf": ChatbotDocumentFormat.PDF,
        }
        try:
            return suffixes[suffix]
        except KeyError as error:
            raise _UnsupportedFormatError(
                f"Unsupported document format: {suffix or 'unknown'}."
            ) from error

    def _extract_parts(
        self,
        snapshot: ChatbotSourceSnapshot,
        document_format: ChatbotDocumentFormat,
    ) -> tuple[_ExtractedPart, ...]:
        if document_format is ChatbotDocumentFormat.PDF:
            return self._extract_pdf(snapshot.content)
        text = snapshot.content.decode("utf-8")
        if document_format is ChatbotDocumentFormat.MARKDOWN:
            return self._extract_markdown(text)
        if document_format is ChatbotDocumentFormat.HTML:
            parser = _StructuredHTMLParser()
            parser.feed(text)
            parser.close()
            return tuple(parser.parts)
        return (_ExtractedPart(text=text),)

    @staticmethod
    def _extract_markdown(text: str) -> tuple[_ExtractedPart, ...]:
        parts: list[_ExtractedPart] = []
        current_section: str | None = None
        current_lines: list[str] = []
        for line in text.splitlines():
            heading = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
            if heading:
                if current_lines:
                    parts.append(
                        _ExtractedPart(
                            text="\n".join(current_lines),
                            section=current_section,
                        )
                    )
                current_section = heading.group(1)
                current_lines = [line]
            else:
                current_lines.append(line)
        if current_lines:
            parts.append(
                _ExtractedPart(
                    text="\n".join(current_lines),
                    section=current_section,
                )
            )
        return tuple(parts)

    @staticmethod
    def _extract_pdf(content: bytes) -> tuple[_ExtractedPart, ...]:
        reader = PdfReader(BytesIO(content))
        return tuple(
            _ExtractedPart(
                text=page.extract_text() or "",
                page_number=page_number,
            )
            for page_number, page in enumerate(reader.pages, start=1)
        )

    @classmethod
    def _assemble_parts(
        cls,
        parts: tuple[_ExtractedPart, ...],
    ) -> tuple[str, tuple[DocumentProvenanceSpan, ...]]:
        text_parts: list[str] = []
        spans: list[DocumentProvenanceSpan] = []
        offset = 0
        for part in parts:
            normalized = cls._normalize_text(part.text)
            if not normalized:
                continue
            if text_parts:
                offset += 2
            start = offset
            text_parts.append(normalized)
            offset += len(normalized)
            spans.append(
                DocumentProvenanceSpan(
                    start_offset=start,
                    end_offset=offset,
                    section=part.section,
                    page_number=part.page_number,
                )
            )
        return "\n\n".join(text_parts), tuple(spans)

    @staticmethod
    def _normalize_text(text: str) -> str:
        normalized = unicodedata.normalize("NFC", text)
        normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
        lines = [line.rstrip() for line in normalized.split("\n")]
        normalized = "\n".join(lines).strip()
        return re.sub(r"\n{3,}", "\n\n", normalized)

    @classmethod
    def _chunk_document(
        cls,
        document: ProcessedChatbotDocument,
        maximum_characters: int,
        overlap_characters: int,
    ) -> tuple[ChatbotDocumentChunk, ...]:
        text = document.normalized_text
        chunks: list[ChatbotDocumentChunk] = []
        start = 0
        while start < len(text):
            end = min(start + maximum_characters, len(text))
            if end < len(text):
                end = cls._choose_chunk_end(text, start, end)
            chunk_text = text[start:end]
            related_spans = tuple(
                span
                for span in document.provenance_spans
                if span.start_offset < end and span.end_offset > start
            )
            chunk_index = len(chunks)
            chunk_id = cls._identifier(
                "chunk",
                document.document_id,
                str(chunk_index),
                str(start),
                str(end),
                chunk_text,
            )
            chunks.append(
                ChatbotDocumentChunk(
                    chunk_id=chunk_id,
                    document_id=document.document_id,
                    instance_id=document.instance_id,
                    revision_id=document.revision_id,
                    source_id=document.source_id,
                    chunk_index=chunk_index,
                    text=chunk_text,
                    start_offset=start,
                    end_offset=end,
                    sections=tuple(
                        dict.fromkeys(
                            span.section
                            for span in related_spans
                            if span.section is not None
                        )
                    ),
                    page_numbers=tuple(
                        dict.fromkeys(
                            span.page_number
                            for span in related_spans
                            if span.page_number is not None
                        )
                    ),
                )
            )
            if end == len(text):
                break
            start = end - overlap_characters
        return tuple(chunks)

    @staticmethod
    def _choose_chunk_end(text: str, start: int, proposed_end: int) -> int:
        minimum_end = start + ((proposed_end - start) // 2)
        for separator in ("\n\n", "\n", " "):
            boundary = text.rfind(separator, minimum_end, proposed_end)
            if boundary >= minimum_end:
                return boundary + len(separator)
        return proposed_end

    @staticmethod
    def _identifier(kind: str, *values: str) -> str:
        payload = "\0".join((kind, *values)).encode("utf-8")
        return sha256(payload).hexdigest()

    @staticmethod
    def _failure(
        request: DocumentProcessingRequest,
        snapshot: ChatbotSourceSnapshot,
        code: ChatbotErrorCode,
        message: str,
    ) -> DocumentProcessingFailure:
        return DocumentProcessingFailure(
            source_id=snapshot.source_id,
            error=ChatbotError(
                code=code,
                operation="process_document",
                message=message,
                instance_id=request.instance_id,
                revision_id=request.revision_id,
            ),
        )


class _UnsupportedFormatError(ValueError):
    """Raised when a snapshot format has no supported extractor."""


class _EmptyDocumentError(ValueError):
    """Raised when extraction produces no usable text."""
