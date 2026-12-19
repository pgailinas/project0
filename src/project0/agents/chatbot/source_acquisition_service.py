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
from html.parser import HTMLParser
from pathlib import Path
import subprocess
from typing import Callable
from urllib.parse import urljoin, urlsplit
from uuid import NAMESPACE_URL, uuid5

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
        maximum_discovered_sources: int = 100,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("Source timeout must be positive.")
        if maximum_redirects < 0:
            raise ValueError("Maximum redirects cannot be negative.")
        if maximum_discovered_sources < 1:
            raise ValueError("Maximum discovered sources must be positive.")
        self._instance_service = instance_service
        self._http_get = http_get
        self._repository_revision_resolver = (
            repository_revision_resolver or _resolve_repository_revision
        )
        self._timeout_seconds = timeout_seconds
        self._maximum_redirects = maximum_redirects
        self._maximum_discovered_sources = maximum_discovered_sources
        self._discovery_levels: dict[str, int] = {}

    def configure(
        self, *, timeout_seconds: float, maximum_redirects: int,
        maximum_acquired_sources: int
    ) -> None:
        if timeout_seconds <= 0 or maximum_redirects < 0 or maximum_acquired_sources < 1:
            raise ValueError("Acquisition configuration values are invalid.")
        self._timeout_seconds = timeout_seconds
        self._maximum_redirects = maximum_redirects
        self._maximum_discovered_sources = maximum_acquired_sources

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

        expanded_sources: list[ChatbotSourceDefinition] = []
        self._discovery_levels = {}
        for source in request.sources:
            try:
                discovered = self._discover(source)
                if not discovered:
                    raise OSError("Source discovery found no supported content.")
                expanded_sources.extend(discovered)
                if (
                    source.source_type in {
                        ChatbotSourceType.DIRECTORY,
                        ChatbotSourceType.WEBSITE,
                    }
                    and len(discovered) >= self._maximum_discovered_sources
                ):
                    failures.append(self._failure(
                        request, source, ChatbotErrorCode.SOURCE_INACCESSIBLE,
                        "Source discovery reached its configured item limit; acquisition is partial.",
                    ))
            except SourceBoundaryError as error:
                failures.append(self._failure(
                    request, source, ChatbotErrorCode.SOURCE_BOUNDARY_VIOLATION,
                    str(error),
                ))
            except (OSError, httpx.HTTPError, ValueError) as error:
                failures.append(self._failure(
                    request, source, ChatbotErrorCode.SOURCE_INACCESSIBLE,
                    f"Source discovery failed: {error}",
                ))

        for source in expanded_sources:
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
        if source.source_type in {
            ChatbotSourceType.WEB_PAGE,
            ChatbotSourceType.WEBSITE,
        }:
            return self._acquire_website(request, source)
        return self._acquire_file(request, source)

    def _discover(
        self, source: ChatbotSourceDefinition
    ) -> list[ChatbotSourceDefinition]:
        if source.source_type in {
            ChatbotSourceType.DIRECTORY,
        }:
            return self._discover_directory(source)
        if source.source_type is ChatbotSourceType.WEBSITE:
            return self._discover_website(source)
        return [source]

    def _discover_directory(
        self, source: ChatbotSourceDefinition
    ) -> list[ChatbotSourceDefinition]:
        boundary = Path(source.boundary).expanduser().resolve()
        directory = Path(source.location).expanduser()
        directory = directory.resolve() if directory.is_absolute() else (boundary / directory).resolve()
        try:
            directory.relative_to(boundary)
        except ValueError as error:
            raise SourceBoundaryError(
                "Discovery directory resolves outside its authorized boundary."
            ) from error
        if not directory.is_dir():
            raise OSError("Discovery location is not a readable directory.")
        suffixes = {".md", ".markdown", ".txt", ".html", ".htm", ".pdf"}
        leaf_type = ChatbotSourceType.FILE
        paths = [
            path for path in sorted(directory.rglob("*"))
            if path.is_file() and path.suffix.casefold() in suffixes
        ][: self._maximum_discovered_sources]
        return [
            self._discovered_definition(
                source, leaf_type, str(path), len(path.relative_to(directory).parts) - 1
            ) for path in paths
        ]

    def _discover_website(
        self, source: ChatbotSourceDefinition
    ) -> list[ChatbotSourceDefinition]:
        pending = [(source.location, 0)]
        seen: set[str] = set()
        discovered: list[ChatbotSourceDefinition] = []
        while pending and len(discovered) < self._maximum_discovered_sources:
            location, depth = pending.pop(0)
            if location in seen:
                continue
            self._validate_web_boundary(location, source.boundary)
            seen.add(location)
            discovered.append(self._discovered_definition(
                source, ChatbotSourceType.WEB_PAGE, location, depth
            ))
            response = self._http_get(
                location, follow_redirects=False, timeout=self._timeout_seconds
            )
            response.raise_for_status()
            parser = _LinkParser()
            parser.feed(response.text)
            for href in parser.links:
                candidate = urljoin(str(response.url), href).split("#", 1)[0]
                suffix = Path(urlsplit(candidate).path).suffix.casefold()
                if suffix and suffix not in {
                    ".md", ".markdown", ".txt", ".html", ".htm", ".pdf",
                }:
                    continue
                try:
                    self._validate_web_boundary(candidate, source.boundary)
                except SourceBoundaryError:
                    continue
                if candidate not in seen:
                    pending.append((candidate, depth + 1))
        return discovered

    def _discovered_definition(
        self,
        parent: ChatbotSourceDefinition,
        source_type: ChatbotSourceType,
        location: str,
        depth: int,
    ) -> ChatbotSourceDefinition:
        definition = ChatbotSourceDefinition(
            source_type=source_type,
            location=location,
            boundary=parent.boundary,
            required=parent.required,
            source_id=str(uuid5(NAMESPACE_URL, f"{parent.source_id}:{location}")),
        )
        self._discovery_levels[definition.source_id] = depth
        return definition

    def _acquire_file(
        self,
        request: SourceAcquisitionRequest,
        source: ChatbotSourceDefinition,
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
        repository_revision = self._repository_revision_resolver(boundary)
        return self._snapshot(
            request=request,
            source=source,
            resolved_location=str(resolved),
            content=content,
            content_type=None,
            repository_revision=repository_revision,
            metadata={
                "authorized_boundary": str(boundary),
                "discovery_level": self._discovery_levels.get(source.source_id, 0),
            },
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
                "discovery_level": self._discovery_levels.get(source.source_id, 0),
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
            location_parts.username
            or location_parts.password
            or boundary_parts.username
            or boundary_parts.password
        ):
            raise SourceBoundaryError(
                "Website source URLs must not contain persisted credentials."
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


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() != "a":
            return
        for name, value in attrs:
            if name.casefold() == "href" and value:
                self.links.append(value)
