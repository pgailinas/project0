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
