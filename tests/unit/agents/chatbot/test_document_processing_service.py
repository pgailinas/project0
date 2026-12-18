"""Verify deterministic Chatbot document extraction and chunking."""

from datetime import UTC, datetime
from hashlib import sha256

import pytest

from project0.agents.chatbot.chatbot_instance_service import (
    ChatbotInstanceService,
    ChatbotServiceError,
)
from project0.agents.chatbot.document_processing_service import (
    ChatbotDocumentProcessingService,
)
from project0.models.chatbot_models import (
    ChatbotDocumentFormat,
    ChatbotErrorCode,
    ChatbotSourceSnapshot,
    ChatbotSourceType,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    DocumentProcessingConfig,
    DocumentProcessingRequest,
    DocumentProcessingStatus,
)


def _create_revision(
    service: ChatbotInstanceService,
    name: str = "Assistant",
) -> tuple[str, str]:
    instance = service.create_instance(
        CreateChatbotInstanceRequest(name=name)
    )
    revision = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )
    return instance.instance_id, revision.revision_id


def _snapshot(
    instance_id: str,
    revision_id: str,
    content: bytes,
    location: str,
    content_type: str | None = None,
    source_id: str = "source-1",
) -> ChatbotSourceSnapshot:
    return ChatbotSourceSnapshot(
        instance_id=instance_id,
        revision_id=revision_id,
        source_id=source_id,
        source_type=ChatbotSourceType.LOCAL_DOCUMENT,
        origin=location,
        resolved_location=location,
        content=content,
        content_sha256=sha256(content).hexdigest(),
        acquired_at=datetime.now(UTC),
        content_type=content_type,
    )


def _request(
    instance_id: str,
    revision_id: str,
    *snapshots: ChatbotSourceSnapshot,
    config: DocumentProcessingConfig | None = None,
) -> DocumentProcessingRequest:
    return DocumentProcessingRequest(
        instance_id=instance_id,
        revision_id=revision_id,
        snapshots=tuple(snapshots),
        config=config or DocumentProcessingConfig(),
    )


def test_extracts_markdown_and_preserves_sections() -> None:
    """Normalize Markdown while retaining heading provenance."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        b"# Overview\r\n\r\nFirst.  \r\n\r\n\r\n## Details\r\nMore.\r\n",
        "/sources/guide.md",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, snapshot)
    )

    document = result.documents[0]
    assert result.status is DocumentProcessingStatus.COMPLETED
    assert document.document_format is ChatbotDocumentFormat.MARKDOWN
    assert document.normalized_text == (
        "# Overview\n\nFirst.\n\n## Details\nMore."
    )
    assert tuple(span.section for span in document.provenance_spans) == (
        "Overview",
        "Details",
    )
    assert result.chunks[0].sections == ("Overview", "Details")


def test_extracts_plain_text_and_applies_configured_overlap() -> None:
    """Create bounded text chunks with exact character overlap."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    text = "alpha beta gamma delta epsilon zeta eta theta"
    snapshot = _snapshot(
        instance_id,
        revision_id,
        text.encode(),
        "/sources/reference.txt",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(
            instance_id,
            revision_id,
            snapshot,
            config=DocumentProcessingConfig(
                maximum_chunk_characters=20,
                overlap_characters=5,
            ),
        )
    )

    assert len(result.chunks) > 1
    for previous, current in zip(result.chunks, result.chunks[1:]):
        assert current.start_offset == previous.end_offset - 5
        assert previous.text[-5:] == current.text[:5]
        assert len(previous.text) <= 20


def test_extracts_structured_html_without_scripts() -> None:
    """Preserve headings, paragraphs, and lists while omitting scripts."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        (
            b"<html><h1>Guide</h1><p>Read <strong>this</strong>.</p>"
            b"<ul><li>First item</li></ul><script>ignore()</script></html>"
        ),
        "https://example.test/guide",
        content_type="text/html; charset=utf-8",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, snapshot)
    )

    document = result.documents[0]
    assert document.document_format is ChatbotDocumentFormat.HTML
    assert document.normalized_text == (
        "# Guide\n\nRead this.\n\n- First item"
    )
    assert "ignore" not in document.normalized_text
    assert result.chunks[0].sections == ("Guide",)


def test_extracts_pdf_pages_with_page_provenance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retain available PDF page numbers in documents and chunks."""

    class FakePage:
        def __init__(self, text: str) -> None:
            self._text = text

        def extract_text(self) -> str:
            return self._text

    class FakeReader:
        def __init__(self, stream: object) -> None:
            del stream
            self.pages = (FakePage("First page"), FakePage("Second page"))

    monkeypatch.setattr(
        "project0.agents.chatbot.document_processing_service.PdfReader",
        FakeReader,
    )
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        b"%PDF fixture",
        "/sources/reference.pdf",
        content_type="application/pdf",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, snapshot)
    )

    assert result.documents[0].normalized_text == "First page\n\nSecond page"
    assert tuple(
        span.page_number
        for span in result.documents[0].provenance_spans
    ) == (1, 2)
    assert result.chunks[0].page_numbers == (1, 2)


def test_document_and_chunk_identifiers_are_deterministic() -> None:
    """Produce stable identifiers for identical scoped processing inputs."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        b"stable content",
        "/sources/stable.txt",
    )
    service = ChatbotDocumentProcessingService(instances)

    first = service.process(_request(instance_id, revision_id, snapshot))
    second = service.process(_request(instance_id, revision_id, snapshot))

    assert first.documents[0].document_id == second.documents[0].document_id
    assert first.chunks[0].chunk_id == second.chunks[0].chunk_id


def test_reports_unsupported_format() -> None:
    """Return a structured failure for an unsupported document type."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        b"binary document",
        "/sources/document.docx",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, snapshot)
    )

    assert result.status is DocumentProcessingStatus.FAILED
    assert (
        result.failures[0].error.code
        is ChatbotErrorCode.UNSUPPORTED_DOCUMENT_FORMAT
    )


def test_reports_empty_extracted_document() -> None:
    """Do not silently accept whitespace-only extracted content."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        b" \n\n ",
        "/sources/empty.txt",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, snapshot)
    )

    assert result.status is DocumentProcessingStatus.FAILED
    assert result.failures[0].error.code is ChatbotErrorCode.EMPTY_DOCUMENT


def test_reports_text_decoding_failure() -> None:
    """Return a structured extraction error for invalid UTF-8 text."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    snapshot = _snapshot(
        instance_id,
        revision_id,
        b"\xff\xfe",
        "/sources/invalid.txt",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, snapshot)
    )

    assert result.status is DocumentProcessingStatus.FAILED
    assert (
        result.failures[0].error.code
        is ChatbotErrorCode.DOCUMENT_EXTRACTION_FAILED
    )


def test_reports_partial_processing() -> None:
    """Retain valid documents while explicitly reporting invalid inputs."""

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    valid = _snapshot(
        instance_id,
        revision_id,
        b"valid",
        "/sources/valid.txt",
        source_id="valid-source",
    )
    invalid = _snapshot(
        instance_id,
        revision_id,
        b"invalid",
        "/sources/invalid.bin",
        source_id="invalid-source",
    )

    result = ChatbotDocumentProcessingService(instances).process(
        _request(instance_id, revision_id, valid, invalid)
    )

    assert result.status is DocumentProcessingStatus.PARTIAL
    assert tuple(document.source_id for document in result.documents) == (
        "valid-source",
    )
    assert result.failures[0].source_id == "invalid-source"


def test_processing_enforces_instance_revision_isolation() -> None:
    """Reject processing under an instance that does not own the revision."""

    instances = ChatbotInstanceService()
    first_instance_id, first_revision_id = _create_revision(
        instances,
        "First",
    )
    second_instance_id, _ = _create_revision(instances, "Second")
    snapshot = _snapshot(
        second_instance_id,
        first_revision_id,
        b"content",
        "/sources/content.txt",
    )
    request = _request(second_instance_id, first_revision_id, snapshot)

    with pytest.raises(ChatbotServiceError) as error_info:
        ChatbotDocumentProcessingService(instances).process(request)

    assert first_instance_id != second_instance_id
    assert error_info.value.error.code is ChatbotErrorCode.IDENTITY_MISMATCH
