"""Verify foundational Chatbot Agent data models."""

from dataclasses import FrozenInstanceError

import pytest

from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotErrorCode,
    ChatbotInstance,
    ChatbotLifecycleStatus,
    ChatbotRevision,
    ChatbotSourceDefinition,
    ChatbotSourceType,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    DocumentProcessingConfig,
    SourceAcquisitionRequest,
)


def test_chatbot_lifecycle_status_values() -> None:
    """Verify the complete foundational lifecycle vocabulary."""

    assert ChatbotLifecycleStatus.PENDING == "pending"
    assert ChatbotLifecycleStatus.RUNNING == "running"
    assert ChatbotLifecycleStatus.COMPLETED == "completed"
    assert (
        ChatbotLifecycleStatus.COMPLETED_WITH_WARNINGS
        == "completed_with_warnings"
    )
    assert ChatbotLifecycleStatus.FAILED == "failed"
    assert ChatbotLifecycleStatus.CANCELLED == "cancelled"


def test_create_instance_request_rejects_blank_name() -> None:
    """Reject a blank chatbot display name at the model boundary."""

    with pytest.raises(ValueError, match="name cannot be empty"):
        CreateChatbotInstanceRequest(name="  ")


def test_revision_request_copies_configuration() -> None:
    """Keep effective settings independent from caller mutation."""

    configuration = {"provider": "stub"}
    request = CreateChatbotRevisionRequest(
        instance_id="instance-1",
        effective_configuration=configuration,
    )
    configuration["provider"] = "changed"

    assert request.effective_configuration == {"provider": "stub"}
    with pytest.raises(TypeError):
        request.effective_configuration["provider"] = "changed"


def test_chatbot_instance_is_immutable() -> None:
    """Prevent direct mutation of chatbot identity records."""

    instance = ChatbotInstance(name="Knowledge Assistant")

    with pytest.raises(FrozenInstanceError):
        instance.name = "Changed"


def test_revision_requires_positive_sequence_number() -> None:
    """Reject invalid revision ordering metadata."""

    with pytest.raises(ValueError, match="sequence number must be positive"):
        ChatbotRevision(
            instance_id="instance-1",
            sequence_number=0,
            effective_configuration={},
        )


def test_failed_revision_requires_structured_error() -> None:
    """Require diagnostics when a revision reports failure."""

    with pytest.raises(ValueError, match="must include an error"):
        ChatbotRevision(
            instance_id="instance-1",
            sequence_number=1,
            effective_configuration={},
            status=ChatbotLifecycleStatus.FAILED,
        )


def test_revision_rejects_mismatched_error_identity() -> None:
    """Prevent an error from being attached across instance boundaries."""

    error = ChatbotError(
        code=ChatbotErrorCode.INVALID_REQUEST,
        operation="prepare",
        message="Invalid request.",
        instance_id="another-instance",
    )

    with pytest.raises(ValueError, match="identity does not match"):
        ChatbotRevision(
            instance_id="instance-1",
            sequence_number=1,
            effective_configuration={},
            status=ChatbotLifecycleStatus.FAILED,
            error=error,
        )


def test_source_definition_requires_explicit_boundary() -> None:
    """Reject source definitions without an authorization boundary."""

    with pytest.raises(ValueError, match="boundary cannot be empty"):
        ChatbotSourceDefinition(
            source_type=ChatbotSourceType.LOCAL_DOCUMENT,
            location="document.md",
            boundary=" ",
        )


def test_source_request_rejects_duplicate_source_ids() -> None:
    """Require unique source identities within one acquisition request."""

    first = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.LOCAL_DOCUMENT,
        location="first.md",
        boundary="/sources",
        source_id="source-1",
    )
    second = ChatbotSourceDefinition(
        source_type=ChatbotSourceType.LOCAL_DOCUMENT,
        location="second.md",
        boundary="/sources",
        source_id="source-1",
    )

    with pytest.raises(ValueError, match="Source identifiers must be unique"):
        SourceAcquisitionRequest(
            instance_id="instance-1",
            revision_id="revision-1",
            sources=(first, second),
        )


def test_document_processing_config_rejects_invalid_overlap() -> None:
    """Require overlap to remain smaller than the chunk size."""

    with pytest.raises(ValueError, match="smaller than"):
        DocumentProcessingConfig(
            maximum_chunk_characters=100,
            overlap_characters=100,
        )
