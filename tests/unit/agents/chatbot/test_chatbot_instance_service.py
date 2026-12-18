"""Verify Chatbot Agent instance and revision management."""

import pytest

from project0.agents.chatbot.chatbot_instance_service import (
    ChatbotInstanceService,
    ChatbotServiceError,
)
from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotErrorCode,
    ChatbotInstanceStatus,
    ChatbotLifecycleStatus,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
)


def test_create_and_list_independent_instances() -> None:
    """Create unique instances while preserving creation order."""

    service = ChatbotInstanceService()
    first = service.create_instance(
        CreateChatbotInstanceRequest(name="First Assistant")
    )
    second = service.create_instance(
        CreateChatbotInstanceRequest(name="Second Assistant")
    )

    assert first.instance_id != second.instance_id
    assert service.list_instances() == (first, second)


def test_create_revision_assigns_sequence_and_updates_instance() -> None:
    """Attach sequential revisions to their owning instance."""

    service = ChatbotInstanceService()
    instance = service.create_instance(
        CreateChatbotInstanceRequest(name="Assistant")
    )
    first = service.create_revision(
        CreateChatbotRevisionRequest(
            instance_id=instance.instance_id,
            effective_configuration={"provider": "stub"},
        )
    )
    second = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )

    updated_instance = service.get_instance(instance.instance_id)
    assert first.sequence_number == 1
    assert second.sequence_number == 2
    assert updated_instance.revision_ids == (
        first.revision_id,
        second.revision_id,
    )
    assert updated_instance.status is ChatbotInstanceStatus.PREPARING


def test_revision_lookup_enforces_instance_ownership() -> None:
    """Prevent cross-instance revision lookup."""

    service = ChatbotInstanceService()
    first = service.create_instance(
        CreateChatbotInstanceRequest(name="First")
    )
    second = service.create_instance(
        CreateChatbotInstanceRequest(name="Second")
    )
    revision = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=first.instance_id)
    )

    with pytest.raises(ChatbotServiceError) as error_info:
        service.get_revision(second.instance_id, revision.revision_id)

    assert error_info.value.error.code is ChatbotErrorCode.IDENTITY_MISMATCH


def test_revision_lifecycle_updates_instance_status() -> None:
    """Apply valid revision transitions and derive instance availability."""

    service = ChatbotInstanceService()
    instance = service.create_instance(
        CreateChatbotInstanceRequest(name="Assistant")
    )
    revision = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )

    running = service.transition_revision(
        instance.instance_id,
        revision.revision_id,
        ChatbotLifecycleStatus.RUNNING,
    )
    completed = service.transition_revision(
        instance.instance_id,
        revision.revision_id,
        ChatbotLifecycleStatus.COMPLETED,
    )

    assert running.status is ChatbotLifecycleStatus.RUNNING
    assert completed.status is ChatbotLifecycleStatus.COMPLETED
    assert (
        service.get_instance(instance.instance_id).status
        is ChatbotInstanceStatus.PREPARED_AWAITING_ACCEPTANCE
    )


def test_terminal_revision_rejects_additional_transition() -> None:
    """Reject invalid transitions from a terminal lifecycle state."""

    service = ChatbotInstanceService()
    instance = service.create_instance(
        CreateChatbotInstanceRequest(name="Assistant")
    )
    revision = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )
    service.transition_revision(
        instance.instance_id,
        revision.revision_id,
        ChatbotLifecycleStatus.CANCELLED,
    )

    with pytest.raises(ChatbotServiceError) as error_info:
        service.transition_revision(
            instance.instance_id,
            revision.revision_id,
            ChatbotLifecycleStatus.RUNNING,
        )

    assert (
        error_info.value.error.code
        is ChatbotErrorCode.INVALID_STATE_TRANSITION
    )


def test_failed_replacement_preserves_prepared_instance() -> None:
    """Keep prior preparation available after a replacement fails."""

    service = ChatbotInstanceService()
    instance = service.create_instance(
        CreateChatbotInstanceRequest(name="Assistant")
    )
    first = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )
    service.transition_revision(
        instance.instance_id,
        first.revision_id,
        ChatbotLifecycleStatus.RUNNING,
    )
    service.transition_revision(
        instance.instance_id,
        first.revision_id,
        ChatbotLifecycleStatus.COMPLETED,
    )
    replacement = service.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )

    failed = service.fail_revision(
        instance.instance_id,
        replacement.revision_id,
        ChatbotError(
            code=ChatbotErrorCode.INVALID_REQUEST,
            operation="prepare_revision",
            message="Replacement preparation failed.",
        ),
    )

    assert failed.status is ChatbotLifecycleStatus.FAILED
    assert failed.error is not None
    assert (
        service.get_instance(instance.instance_id).status
        is ChatbotInstanceStatus.PREPARED_AWAITING_ACCEPTANCE
    )


def test_missing_instance_returns_structured_error() -> None:
    """Report missing identities without leaking internal state."""

    service = ChatbotInstanceService()

    with pytest.raises(ChatbotServiceError) as error_info:
        service.get_instance("missing-instance")

    assert error_info.value.error.code is ChatbotErrorCode.INSTANCE_NOT_FOUND
    assert error_info.value.error.retryable is False
