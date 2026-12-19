"""Verify bounded Chatbot Agent source acquisition and provenance."""

from pathlib import Path

import httpx
import pytest

from project0.agents.chatbot.chatbot_instance_service import (
    ChatbotInstanceService,
    ChatbotServiceError,
)
from project0.agents.chatbot.source_acquisition_service import (
    ChatbotSourceAcquisitionService,
)
from project0.models.chatbot_models import (
    ChatbotErrorCode,
    ChatbotSourceDefinition,
    ChatbotSourceType,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    SourceAcquisitionRequest,
    SourceAcquisitionStatus,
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


def _request(
    instance_id: str,
    revision_id: str,
    *sources: ChatbotSourceDefinition,
) -> SourceAcquisitionRequest:
    return SourceAcquisitionRequest(
        instance_id=instance_id,
        revision_id=revision_id,
        sources=tuple(sources),
    )


def _response(
    url: str,
    content: bytes = b"source content",
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    return httpx.Response(
        status_code,
        content=content,
        headers=headers,
        request=httpx.Request("GET", url),
    )


def test_acquires_local_document_with_provenance(tmp_path: Path) -> None:
    """Read a bounded local file and retain revision-scoped provenance."""

    source_path = tmp_path / "guide.md"
    source_path.write_text("# Guide\n", encoding="utf-8")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="guide.md",
        boundary=str(tmp_path),
    )

    result = ChatbotSourceAcquisitionService(instances).acquire(
        _request(instance_id, revision_id, source)
    )

    snapshot = result.snapshots[0]
    assert result.status is SourceAcquisitionStatus.COMPLETED
    assert snapshot.instance_id == instance_id
    assert snapshot.revision_id == revision_id
    assert snapshot.content == b"# Guide\n"
    assert len(snapshot.content_sha256) == 64
    assert snapshot.acquired_at.tzinfo is not None
    assert source_path.read_text(encoding="utf-8") == "# Guide\n"


def test_rejects_local_path_outside_authorized_boundary(
    tmp_path: Path,
) -> None:
    """Fail closed when a local path escapes its authorized root."""

    boundary = tmp_path / "allowed"
    boundary.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text("outside", encoding="utf-8")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="../outside.md",
        boundary=str(boundary),
    )

    result = ChatbotSourceAcquisitionService(instances).acquire(
        _request(instance_id, revision_id, source)
    )

    assert result.status is SourceAcquisitionStatus.FAILED
    assert not result.snapshots
    assert (
        result.failures[0].error.code
        is ChatbotErrorCode.SOURCE_BOUNDARY_VIOLATION
    )


def test_acquires_repository_file_with_revision(tmp_path: Path) -> None:
    """Associate repository content with its supplied revision identity."""

    source_path = tmp_path / "docs" / "reference.txt"
    source_path.parent.mkdir()
    source_path.write_text("reference", encoding="utf-8")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="docs/reference.txt",
        boundary=str(tmp_path),
    )
    acquisition = ChatbotSourceAcquisitionService(
        instances,
        repository_revision_resolver=lambda root: "commit-123",
    )

    result = acquisition.acquire(
        _request(instance_id, revision_id, source)
    )

    assert result.snapshots[0].repository_revision == "commit-123"
    assert result.snapshots[0].content == b"reference"


def test_acquires_only_explicit_website_url() -> None:
    """Do not crawl links found in acquired website content."""

    requested_urls: list[str] = []

    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        requested_urls.append(url)
        return _response(
            url,
            content=b'<a href="/docs/other">Other</a>',
            headers={"content-type": "text/html"},
        )

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.WEB_PAGE,
        location="https://example.test/docs/start",
        boundary="https://example.test/docs",
    )

    result = ChatbotSourceAcquisitionService(
        instances,
        http_get=fake_get,
    ).acquire(_request(instance_id, revision_id, source))

    assert result.status is SourceAcquisitionStatus.COMPLETED
    assert requested_urls == ["https://example.test/docs/start"]
    assert result.snapshots[0].content_type == "text/html"


def test_rejects_redirect_outside_website_boundary() -> None:
    """Validate every redirect before acquiring its destination."""

    requested_urls: list[str] = []

    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        requested_urls.append(url)
        return _response(
            url,
            status_code=302,
            headers={"location": "https://outside.test/document"},
        )

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.WEB_PAGE,
        location="https://example.test/docs/start",
        boundary="https://example.test/docs",
    )

    result = ChatbotSourceAcquisitionService(
        instances,
        http_get=fake_get,
    ).acquire(_request(instance_id, revision_id, source))

    assert result.status is SourceAcquisitionStatus.FAILED
    assert requested_urls == ["https://example.test/docs/start"]
    assert (
        result.failures[0].error.code
        is ChatbotErrorCode.SOURCE_BOUNDARY_VIOLATION
    )


def test_reports_duplicate_content(tmp_path: Path) -> None:
    """Retain both origins while identifying duplicate source bytes."""

    (tmp_path / "first.txt").write_text("same", encoding="utf-8")
    (tmp_path / "second.txt").write_text("same", encoding="utf-8")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    first = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="first.txt",
        boundary=str(tmp_path),
    )
    second = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="second.txt",
        boundary=str(tmp_path),
    )

    result = ChatbotSourceAcquisitionService(instances).acquire(
        _request(instance_id, revision_id, first, second)
    )

    assert result.duplicate_count == 1
    assert result.snapshots[1].duplicate_of_source_id == first.source_id
    assert result.snapshots[0].origin != result.snapshots[1].origin


def test_partial_acquisition_is_not_reported_as_completed(
    tmp_path: Path,
) -> None:
    """Keep successful snapshots while exposing every failed source."""

    (tmp_path / "available.txt").write_text("available", encoding="utf-8")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    available = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="available.txt",
        boundary=str(tmp_path),
    )
    missing = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="missing.txt",
        boundary=str(tmp_path),
    )

    result = ChatbotSourceAcquisitionService(instances).acquire(
        _request(instance_id, revision_id, available, missing)
    )

    assert result.status is SourceAcquisitionStatus.PARTIAL
    assert len(result.snapshots) == 1
    assert len(result.failures) == 1
    assert result.failures[0].required is True


def test_empty_source_is_reported_as_failed(tmp_path: Path) -> None:
    """Do not represent empty authoritative material as acquired content."""

    (tmp_path / "empty.txt").write_bytes(b"")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.FILE,
        location="empty.txt",
        boundary=str(tmp_path),
    )

    result = ChatbotSourceAcquisitionService(instances).acquire(
        _request(instance_id, revision_id, source)
    )

    assert result.status is SourceAcquisitionStatus.FAILED
    assert "empty" in result.failures[0].error.message


def test_acquisition_enforces_instance_revision_isolation() -> None:
    """Reject a revision associated with a different instance."""

    instances = ChatbotInstanceService()
    first_instance_id, first_revision_id = _create_revision(
        instances,
        "First",
    )
    second_instance_id, _ = _create_revision(instances, "Second")
    source = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.WEB_PAGE,
        location="https://example.test/docs",
        boundary="https://example.test/docs",
    )

    with pytest.raises(ChatbotServiceError) as error_info:
        ChatbotSourceAcquisitionService(instances).acquire(
            _request(second_instance_id, first_revision_id, source)
        )

    assert first_instance_id != second_instance_id
    assert error_info.value.error.code is ChatbotErrorCode.IDENTITY_MISMATCH


def test_discovers_supported_documents_within_directory_boundary(tmp_path: Path) -> None:
    documents = tmp_path / "documents"
    documents.mkdir()
    (documents / "one.md").write_text("one", encoding="utf-8")
    (documents / "two.txt").write_text("two", encoding="utf-8")
    (documents / "ignored.bin").write_bytes(b"ignored")
    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        ChatbotSourceType.DIRECTORY, str(documents), str(tmp_path)
    )

    result = ChatbotSourceAcquisitionService(instances).acquire(
        _request(instance_id, revision_id, source)
    )

    assert result.status is SourceAcquisitionStatus.COMPLETED
    assert {Path(item.resolved_location).name for item in result.snapshots} == {
        "one.md", "two.txt"
    }


def test_website_discovery_stays_within_authorized_boundary() -> None:
    requested: list[str] = []

    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        requested.append(url)
        content = (
            b'<a href="/docs/inside">Inside</a><a href="/outside">Outside</a>'
            if url.endswith("/start") else b"inside"
        )
        return _response(url, content=content, headers={"content-type": "text/html"})

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    source = ChatbotSourceDefinition(
        ChatbotSourceType.WEBSITE,
        "https://example.test/docs/start",
        "https://example.test/docs",
    )
    result = ChatbotSourceAcquisitionService(
        instances, http_get=fake_get
    ).acquire(_request(instance_id, revision_id, source))

    assert result.status is SourceAcquisitionStatus.COMPLETED
    assert all("/outside" not in value for value in requested)
    assert {item.resolved_location for item in result.snapshots} == {
        "https://example.test/docs/start",
        "https://example.test/docs/inside",
    }


def test_website_discovery_recurses_without_a_depth_setting() -> None:
    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        level = int(url.rsplit("/", 1)[-1])
        content = (
            f'<a href="/docs/{level + 1}">Next</a>'.encode()
            if level < 4 else b"complete"
        )
        return _response(url, content=content, headers={"content-type": "text/html"})

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    result = ChatbotSourceAcquisitionService(
        instances, http_get=fake_get, maximum_discovered_sources=10
    ).acquire(_request(
        instance_id,
        revision_id,
        ChatbotSourceDefinition(
            ChatbotSourceType.WEBSITE,
            "https://example.test/docs/0",
            "https://example.test/docs",
        ),
    ))

    assert result.status is SourceAcquisitionStatus.COMPLETED
    assert len(result.snapshots) == 5
    assert max(item.metadata["discovery_level"] for item in result.snapshots) == 4


def test_discovery_limit_is_reported_as_partial() -> None:
    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        level = int(url.rsplit("/", 1)[-1])
        return _response(
            url,
            content=f'<a href="/docs/{level + 1}">Next</a>'.encode(),
            headers={"content-type": "text/html"},
        )

    instances = ChatbotInstanceService()
    instance_id, revision_id = _create_revision(instances)
    result = ChatbotSourceAcquisitionService(
        instances, http_get=fake_get, maximum_discovered_sources=2
    ).acquire(_request(
        instance_id,
        revision_id,
        ChatbotSourceDefinition(
            ChatbotSourceType.WEBSITE,
            "https://example.test/docs/0",
            "https://example.test/docs",
        ),
    ))

    assert result.status is SourceAcquisitionStatus.PARTIAL
    assert "partial" in result.failures[0].error.message
