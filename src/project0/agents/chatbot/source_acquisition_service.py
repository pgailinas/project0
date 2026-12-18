# ============================================================
# Project0 - Chatbot Source Acquisition Service
#
# File: source_acquisition_service.py
#
# Purpose:
#     Acquire explicitly authorized local, website, and
#     repository source content with provenance.
# ============================================================

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
import subprocess
from typing import Callable
from urllib.parse import urljoin, urlsplit

import httpx

from project0.interfaces.chatbot_interfaces import (
    ChatbotInstanceServiceProtocol,
)
from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotErrorCode,
    ChatbotSourceDefinition,
    ChatbotSourceSnapshot,
    ChatbotSourceType,
    SourceAcquisitionFailure,
    SourceAcquisitionRequest,
    SourceAcquisitionResult,
    SourceAcquisitionStatus,
)


HttpGet = Callable[..., httpx.Response]
RepositoryRevisionResolver = Callable[[Path], str | None]


class SourceBoundaryError(ValueError):
    """Raised when a requested source resolves outside its boundary."""


class ChatbotSourceAcquisitionService:
    """Acquire source bytes without modifying source material."""

    def __init__(
        self,
        instance_service: ChatbotInstanceServiceProtocol,
        http_get: HttpGet = httpx.get,
        repository_revision_resolver: RepositoryRevisionResolver | None = None,
        timeout_seconds: float = 30.0,
        maximum_redirects: int = 5,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("Source timeout must be positive.")
        if maximum_redirects < 0:
            raise ValueError("Maximum redirects cannot be negative.")
        self._instance_service = instance_service
        self._http_get = http_get
        self._repository_revision_resolver = (
            repository_revision_resolver or _resolve_repository_revision
        )
        self._timeout_seconds = timeout_seconds
        self._maximum_redirects = maximum_redirects

    def acquire(
        self,
        request: SourceAcquisitionRequest,
    ) -> SourceAcquisitionResult:
        """Acquire every explicitly defined source for one revision."""

        self._instance_service.get_revision(
            request.instance_id,
            request.revision_id,
        )
        snapshots: list[ChatbotSourceSnapshot] = []
        failures: list[SourceAcquisitionFailure] = []
        first_source_by_digest: dict[str, str] = {}

        for source in request.sources:
            try:
                snapshot = self._acquire_source(request, source)
            except SourceBoundaryError as error:
                failures.append(
                    self._failure(
                        request,
                        source,
                        ChatbotErrorCode.SOURCE_BOUNDARY_VIOLATION,
                        str(error),
                    )
                )
                continue
            except (OSError, httpx.HTTPError, ValueError) as error:
                failures.append(
                    self._failure(
                        request,
                        source,
                        ChatbotErrorCode.SOURCE_INACCESSIBLE,
                        f"Source could not be acquired: {error}",
                    )
                )
                continue

            duplicate_of = first_source_by_digest.get(
                snapshot.content_sha256
            )
            if duplicate_of is None:
                first_source_by_digest[snapshot.content_sha256] = (
                    source.source_id
                )
            else:
                snapshot = ChatbotSourceSnapshot(
                    instance_id=snapshot.instance_id,
                    revision_id=snapshot.revision_id,
                    source_id=snapshot.source_id,
                    source_type=snapshot.source_type,
                    origin=snapshot.origin,
                    resolved_location=snapshot.resolved_location,
                    content=snapshot.content,
                    content_sha256=snapshot.content_sha256,
                    acquired_at=snapshot.acquired_at,
                    content_type=snapshot.content_type,
                    repository_revision=snapshot.repository_revision,
                    duplicate_of_source_id=duplicate_of,
                    metadata=snapshot.metadata,
                )
            snapshots.append(snapshot)

        if failures and snapshots:
            status = SourceAcquisitionStatus.PARTIAL
        elif failures:
            status = SourceAcquisitionStatus.FAILED
        else:
            status = SourceAcquisitionStatus.COMPLETED

        return SourceAcquisitionResult(
            request_id=request.request_id,
            instance_id=request.instance_id,
            revision_id=request.revision_id,
            status=status,
            snapshots=tuple(snapshots),
            failures=tuple(failures),
        )

    def _acquire_source(
        self,
        request: SourceAcquisitionRequest,
        source: ChatbotSourceDefinition,
    ) -> ChatbotSourceSnapshot:
        if source.source_type is ChatbotSourceType.WEBSITE:
            return self._acquire_website(request, source)
        if source.source_type is ChatbotSourceType.REPOSITORY:
            return self._acquire_file(request, source, repository=True)
        return self._acquire_file(request, source, repository=False)

    def _acquire_file(
        self,
        request: SourceAcquisitionRequest,
        source: ChatbotSourceDefinition,
        repository: bool,
    ) -> ChatbotSourceSnapshot:
        boundary = Path(source.boundary).expanduser().resolve()
        location = Path(source.location).expanduser()
        resolved = (
            location.resolve()
            if location.is_absolute()
            else (boundary / location).resolve()
        )
        try:
            resolved.relative_to(boundary)
        except ValueError as error:
            raise SourceBoundaryError(
                "Source path resolves outside its authorized boundary."
            ) from error
        if not boundary.is_dir():
            raise OSError("Authorized source boundary is not a directory.")
        if not resolved.is_file():
            raise OSError("Authorized source is not a readable file.")

        content = resolved.read_bytes()
        repository_revision = None
        if repository:
            repository_revision = self._repository_revision_resolver(boundary)
        return self._snapshot(
            request=request,
            source=source,
            resolved_location=str(resolved),
            content=content,
            content_type=None,
            repository_revision=repository_revision,
            metadata={"authorized_boundary": str(boundary)},
        )

    def _acquire_website(
        self,
        request: SourceAcquisitionRequest,
        source: ChatbotSourceDefinition,
    ) -> ChatbotSourceSnapshot:
        current_url = source.location
        self._validate_web_boundary(current_url, source.boundary)
        redirects = 0

        while True:
            response = self._http_get(
                current_url,
                follow_redirects=False,
                timeout=self._timeout_seconds,
            )
            if not response.is_redirect:
                response.raise_for_status()
                self._validate_web_boundary(
                    str(response.url),
                    source.boundary,
                )
                break
            if redirects >= self._maximum_redirects:
                raise ValueError("Source exceeded the redirect limit.")
            redirect_location = response.headers.get("location")
            if not redirect_location:
                raise ValueError("Source redirect did not include a location.")
            current_url = urljoin(current_url, redirect_location)
            self._validate_web_boundary(current_url, source.boundary)
            redirects += 1

        return self._snapshot(
            request=request,
            source=source,
            resolved_location=str(response.url),
            content=response.content,
            content_type=response.headers.get("content-type"),
            repository_revision=None,
            metadata={
                "authorized_boundary": source.boundary,
                "http_status": response.status_code,
                "redirect_count": redirects,
            },
        )

    @staticmethod
    def _validate_web_boundary(location: str, boundary: str) -> None:
        location_parts = urlsplit(location)
        boundary_parts = urlsplit(boundary)
        if location_parts.scheme not in {"http", "https"}:
            raise SourceBoundaryError(
                "Website source must use HTTP or HTTPS."
            )
        if (
            location_parts.scheme.casefold()
            != boundary_parts.scheme.casefold()
            or location_parts.netloc.casefold()
            != boundary_parts.netloc.casefold()
        ):
            raise SourceBoundaryError(
                "Website source resolves outside its authorized origin."
            )
        boundary_path = boundary_parts.path.rstrip("/") or "/"
        location_path = location_parts.path or "/"
        if boundary_path != "/" and not (
            location_path == boundary_path
            or location_path.startswith(f"{boundary_path}/")
        ):
            raise SourceBoundaryError(
                "Website source resolves outside its authorized path."
            )

    @staticmethod
    def _snapshot(
        request: SourceAcquisitionRequest,
        source: ChatbotSourceDefinition,
        resolved_location: str,
        content: bytes,
        content_type: str | None,
        repository_revision: str | None,
        metadata: dict[str, object],
    ) -> ChatbotSourceSnapshot:
        if not content:
            raise ValueError("Source content is empty.")
        return ChatbotSourceSnapshot(
            instance_id=request.instance_id,
            revision_id=request.revision_id,
            source_id=source.source_id,
            source_type=source.source_type,
            origin=source.location,
            resolved_location=resolved_location,
            content=content,
            content_sha256=sha256(content).hexdigest(),
            acquired_at=datetime.now(UTC),
            content_type=content_type,
            repository_revision=repository_revision,
            metadata=metadata,
        )

    @staticmethod
    def _failure(
        request: SourceAcquisitionRequest,
        source: ChatbotSourceDefinition,
        code: ChatbotErrorCode,
        message: str,
    ) -> SourceAcquisitionFailure:
        return SourceAcquisitionFailure(
            source_id=source.source_id,
            required=source.required,
            error=ChatbotError(
                code=code,
                operation="acquire_source",
                message=message,
                instance_id=request.instance_id,
                revision_id=request.revision_id,
            ),
        )


def _resolve_repository_revision(repository_root: Path) -> str | None:
    """Return the repository HEAD when available without changing Git state."""

    try:
        result = subprocess.run(
            ["git", "-C", str(repository_root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    revision = result.stdout.strip()
    return revision or None
