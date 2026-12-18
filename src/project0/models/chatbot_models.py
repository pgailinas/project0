# ============================================================
# Project0 - Chatbot Agent Models
#
# File: chatbot_models.py
#
# Purpose:
#     Define foundational Chatbot Agent instance, revision,
#     lifecycle, and error records.
# ============================================================

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from types import MappingProxyType
from typing import Mapping
from uuid import uuid4


class ChatbotLifecycleStatus(StrEnum):
    """Supported Chatbot Agent operation lifecycle states."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_WARNINGS = "completed_with_warnings"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ChatbotInstanceStatus(StrEnum):
    """Availability states for one chatbot instance."""

    UNPREPARED = "unprepared"
    PREPARING = "preparing"
    PREPARED_AWAITING_ACCEPTANCE = "prepared_awaiting_acceptance"
    ACCEPTED = "accepted"
    FAILED = "failed"
    RETIRED = "retired"


class ChatbotErrorCode(StrEnum):
    """Foundational Chatbot Agent error categories."""

    INVALID_REQUEST = "invalid_request"
    INSTANCE_NOT_FOUND = "instance_not_found"
    REVISION_NOT_FOUND = "revision_not_found"
    INVALID_STATE_TRANSITION = "invalid_state_transition"
    IDENTITY_MISMATCH = "identity_mismatch"
    SOURCE_BOUNDARY_VIOLATION = "source_boundary_violation"
    SOURCE_INACCESSIBLE = "source_inaccessible"


class ChatbotSourceType(StrEnum):
    """Supported authoritative source location types."""

    LOCAL_DOCUMENT = "local_document"
    WEBSITE = "website"
    REPOSITORY = "repository"


class SourceAcquisitionStatus(StrEnum):
    """Aggregate outcomes for one source acquisition request."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ChatbotError:
    """Safe structured error associated with a chatbot operation."""

    code: ChatbotErrorCode
    operation: str
    message: str
    retryable: bool = False
    instance_id: str | None = None
    revision_id: str | None = None

    def __post_init__(self) -> None:
        _require_nonblank(self.operation, "Error operation")
        _require_nonblank(self.message, "Error message")


@dataclass(frozen=True, slots=True)
class ChatbotSourceDefinition:
    """One user-authorized source and its explicit access boundary."""

    source_type: ChatbotSourceType
    location: str
    boundary: str
    required: bool = True
    source_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.source_id, "Source identifier")
        _require_nonblank(self.location, "Source location")
        _require_nonblank(self.boundary, "Source boundary")


@dataclass(frozen=True, slots=True)
class SourceAcquisitionRequest:
    """Request to acquire sources for one chatbot revision."""

    instance_id: str
    revision_id: str
    sources: tuple[ChatbotSourceDefinition, ...]
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.request_id, "Request identifier")
        if not self.sources:
            raise ValueError("At least one source definition is required.")
        source_ids = tuple(source.source_id for source in self.sources)
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Source identifiers must be unique.")


@dataclass(frozen=True, slots=True)
class ChatbotSourceSnapshot:
    """Read-only acquired bytes with traceable provenance."""

    instance_id: str
    revision_id: str
    source_id: str
    source_type: ChatbotSourceType
    origin: str
    resolved_location: str
    content: bytes
    content_sha256: str
    acquired_at: datetime
    content_type: str | None = None
    repository_revision: str | None = None
    duplicate_of_source_id: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.source_id, "Source identifier")
        _require_nonblank(self.origin, "Source origin")
        _require_nonblank(self.resolved_location, "Resolved source location")
        _require_nonblank(self.content_sha256, "Source content hash")
        if len(self.content_sha256) != 64:
            raise ValueError("Source content hash must be a SHA-256 digest.")
        object.__setattr__(
            self,
            "metadata",
            MappingProxyType(dict(self.metadata)),
        )

    @property
    def byte_count(self) -> int:
        """Return the acquired content size in bytes."""

        return len(self.content)


@dataclass(frozen=True, slots=True)
class SourceAcquisitionFailure:
    """One source that could not be acquired."""

    source_id: str
    required: bool
    error: ChatbotError

    def __post_init__(self) -> None:
        _require_nonblank(self.source_id, "Source identifier")


@dataclass(frozen=True, slots=True)
class SourceAcquisitionResult:
    """Aggregate source snapshots and explicit acquisition failures."""

    request_id: str
    instance_id: str
    revision_id: str
    status: SourceAcquisitionStatus
    snapshots: tuple[ChatbotSourceSnapshot, ...] = ()
    failures: tuple[SourceAcquisitionFailure, ...] = ()
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        _require_nonblank(self.request_id, "Request identifier")
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        if self.status is SourceAcquisitionStatus.COMPLETED and self.failures:
            raise ValueError(
                "Completed acquisition cannot contain source failures."
            )
        if self.status is SourceAcquisitionStatus.PARTIAL and (
            not self.snapshots or not self.failures
        ):
            raise ValueError(
                "Partial acquisition requires snapshots and failures."
            )
        if self.status is SourceAcquisitionStatus.FAILED:
            if self.snapshots:
                raise ValueError("Failed acquisition cannot contain snapshots.")
            if not self.failures:
                raise ValueError("Failed acquisition requires source failures.")
        for snapshot in self.snapshots:
            if (
                snapshot.instance_id != self.instance_id
                or snapshot.revision_id != self.revision_id
            ):
                raise ValueError(
                    "Source snapshot identity does not match the result."
                )

    @property
    def duplicate_count(self) -> int:
        """Return the number of snapshots duplicating earlier content."""

        return sum(
            snapshot.duplicate_of_source_id is not None
            for snapshot in self.snapshots
        )


@dataclass(frozen=True, slots=True)
class CreateChatbotInstanceRequest:
    """Request to establish an independently identified chatbot."""

    name: str
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.name, "Chatbot instance name")
        _require_nonblank(self.request_id, "Request identifier")


@dataclass(frozen=True, slots=True)
class CreateChatbotRevisionRequest:
    """Request to create an immutable revision identity."""

    instance_id: str
    effective_configuration: Mapping[str, object] = field(
        default_factory=dict
    )
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.request_id, "Request identifier")
        object.__setattr__(
            self,
            "effective_configuration",
            MappingProxyType(dict(self.effective_configuration)),
        )


@dataclass(frozen=True, slots=True)
class ChatbotRevision:
    """One preparation revision belonging to a chatbot instance."""

    instance_id: str
    sequence_number: int
    effective_configuration: Mapping[str, object]
    revision_id: str = field(default_factory=lambda: str(uuid4()))
    status: ChatbotLifecycleStatus = ChatbotLifecycleStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    error: ChatbotError | None = None

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        if self.sequence_number < 1:
            raise ValueError("Revision sequence number must be positive.")
        if self.updated_at < self.created_at:
            raise ValueError(
                "Revision update time cannot precede its creation time."
            )
        if self.status is ChatbotLifecycleStatus.FAILED and self.error is None:
            raise ValueError("A failed revision must include an error.")
        if self.error is not None:
            if self.error.instance_id not in (None, self.instance_id):
                raise ValueError(
                    "Revision error instance identity does not match."
                )
            if self.error.revision_id not in (None, self.revision_id):
                raise ValueError(
                    "Revision error revision identity does not match."
                )
        object.__setattr__(
            self,
            "effective_configuration",
            MappingProxyType(dict(self.effective_configuration)),
        )


@dataclass(frozen=True, slots=True)
class ChatbotInstance:
    """One independently identified chatbot and its revision references."""

    name: str
    instance_id: str = field(default_factory=lambda: str(uuid4()))
    status: ChatbotInstanceStatus = ChatbotInstanceStatus.UNPREPARED
    revision_ids: tuple[str, ...] = ()
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        _require_nonblank(self.name, "Chatbot instance name")
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        if self.updated_at < self.created_at:
            raise ValueError(
                "Instance update time cannot precede its creation time."
            )
        if len(self.revision_ids) != len(set(self.revision_ids)):
            raise ValueError("Chatbot revision identifiers must be unique.")
        for revision_id in self.revision_ids:
            _require_nonblank(revision_id, "Chatbot revision identifier")


def _require_nonblank(value: str, description: str) -> None:
    """Require a nonblank string value."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{description} cannot be empty.")
