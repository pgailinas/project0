# ============================================================
# Project0 - Chatbot Instance Service
#
# File: chatbot_instance_service.py
#
# Purpose:
#     Manage in-process Chatbot Agent instance and revision
#     identities and lifecycle transitions.
# ============================================================

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotErrorCode,
    ChatbotInstance,
    ChatbotInstanceStatus,
    ChatbotLifecycleStatus,
    ChatbotRevision,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
)


_ALLOWED_REVISION_TRANSITIONS = {
    ChatbotLifecycleStatus.PENDING: frozenset(
        {
            ChatbotLifecycleStatus.RUNNING,
            ChatbotLifecycleStatus.FAILED,
            ChatbotLifecycleStatus.CANCELLED,
        }
    ),
    ChatbotLifecycleStatus.RUNNING: frozenset(
        {
            ChatbotLifecycleStatus.COMPLETED,
            ChatbotLifecycleStatus.COMPLETED_WITH_WARNINGS,
            ChatbotLifecycleStatus.FAILED,
            ChatbotLifecycleStatus.CANCELLED,
        }
    ),
}


class ChatbotServiceError(ValueError):
    """Exception carrying a safe structured Chatbot Agent error."""

    def __init__(self, error: ChatbotError) -> None:
        super().__init__(error.message)
        self.error = error


class ChatbotInstanceService:
    """Manage Chatbot Agent identities in the current process."""

    def __init__(self) -> None:
        self._instances: dict[str, ChatbotInstance] = {}
        self._revisions: dict[str, ChatbotRevision] = {}

    def create_instance(
        self,
        request: CreateChatbotInstanceRequest,
    ) -> ChatbotInstance:
        """Create an independently identified chatbot instance."""

        instance = ChatbotInstance(name=request.name.strip())
        self._instances[instance.instance_id] = instance
        return instance

    def get_instance(self, instance_id: str) -> ChatbotInstance:
        """Return one chatbot instance."""

        self._require_identifier(instance_id, "Instance identifier")
        instance = self._instances.get(instance_id)
        if instance is None:
            raise self._error(
                code=ChatbotErrorCode.INSTANCE_NOT_FOUND,
                operation="get_instance",
                message="The requested chatbot instance does not exist.",
                instance_id=instance_id,
            )
        return instance

    def list_instances(self) -> tuple[ChatbotInstance, ...]:
        """Return chatbot instances in creation order."""

        return tuple(self._instances.values())

    def restore_instance(
        self,
        instance: ChatbotInstance,
        revisions: tuple[ChatbotRevision, ...],
    ) -> None:
        """Restore a validated persistent instance without changing identity."""

        if instance.instance_id in self._instances:
            raise ValueError("The chatbot instance is already open.")
        if tuple(revision.revision_id for revision in revisions) != instance.revision_ids:
            raise ValueError("Persistent revision identities do not match the instance manifest.")
        if any(revision.instance_id != instance.instance_id for revision in revisions):
            raise ValueError("Persistent revision ownership is invalid.")
        self._instances[instance.instance_id] = instance
        self._revisions.update({revision.revision_id: revision for revision in revisions})

    def remove_instance(self, instance_id: str) -> None:
        """Release one open instance from process memory without deleting files."""

        instance = self.get_instance(instance_id)
        for revision_id in instance.revision_ids:
            self._revisions.pop(revision_id, None)
        del self._instances[instance_id]

    def create_revision(
        self,
        request: CreateChatbotRevisionRequest,
    ) -> ChatbotRevision:
        """Create the next revision for a chatbot instance."""

        instance = self.get_instance(request.instance_id)
        revision = ChatbotRevision(
            instance_id=instance.instance_id,
            sequence_number=len(instance.revision_ids) + 1,
            effective_configuration=request.effective_configuration,
        )
        self._revisions[revision.revision_id] = revision
        self._instances[instance.instance_id] = replace(
            instance,
            status=ChatbotInstanceStatus.PREPARING,
            revision_ids=(*instance.revision_ids, revision.revision_id),
            updated_at=datetime.now(UTC),
        )
        return revision

    def get_revision(
        self,
        instance_id: str,
        revision_id: str,
    ) -> ChatbotRevision:
        """Return a revision owned by the specified instance."""

        self.get_instance(instance_id)
        self._require_identifier(revision_id, "Revision identifier")
        revision = self._revisions.get(revision_id)
        if revision is None:
            raise self._error(
                code=ChatbotErrorCode.REVISION_NOT_FOUND,
                operation="get_revision",
                message="The requested chatbot revision does not exist.",
                instance_id=instance_id,
                revision_id=revision_id,
            )
        if revision.instance_id != instance_id:
            raise self._error(
                code=ChatbotErrorCode.IDENTITY_MISMATCH,
                operation="get_revision",
                message=(
                    "The chatbot revision does not belong to the requested "
                    "instance."
                ),
                instance_id=instance_id,
                revision_id=revision_id,
            )
        return revision

    def list_revisions(
        self,
        instance_id: str,
    ) -> tuple[ChatbotRevision, ...]:
        """Return revisions for one chatbot instance in sequence order."""

        instance = self.get_instance(instance_id)
        return tuple(
            self._revisions[revision_id]
            for revision_id in instance.revision_ids
        )

    def transition_revision(
        self,
        instance_id: str,
        revision_id: str,
        status: ChatbotLifecycleStatus,
    ) -> ChatbotRevision:
        """Apply one valid lifecycle transition to a revision."""

        revision = self.get_revision(instance_id, revision_id)
        if status is ChatbotLifecycleStatus.FAILED:
            raise self._error(
                code=ChatbotErrorCode.INVALID_REQUEST,
                operation="transition_revision",
                message="Use fail_revision to record a failed revision.",
                instance_id=instance_id,
                revision_id=revision_id,
            )
        self._validate_transition(revision, status)
        return self._replace_revision(revision, status=status)

    def fail_revision(
        self,
        instance_id: str,
        revision_id: str,
        error: ChatbotError,
    ) -> ChatbotRevision:
        """Fail a revision while retaining its structured error."""

        revision = self.get_revision(instance_id, revision_id)
        if error.instance_id not in (None, instance_id):
            raise self._error(
                code=ChatbotErrorCode.IDENTITY_MISMATCH,
                operation="fail_revision",
                message="The failure instance identity does not match.",
                instance_id=instance_id,
                revision_id=revision_id,
            )
        if error.revision_id not in (None, revision_id):
            raise self._error(
                code=ChatbotErrorCode.IDENTITY_MISMATCH,
                operation="fail_revision",
                message="The failure revision identity does not match.",
                instance_id=instance_id,
                revision_id=revision_id,
            )
        self._validate_transition(revision, ChatbotLifecycleStatus.FAILED)
        scoped_error = replace(
            error,
            instance_id=instance_id,
            revision_id=revision_id,
        )
        return self._replace_revision(
            revision,
            status=ChatbotLifecycleStatus.FAILED,
            error=scoped_error,
        )

    def _replace_revision(
        self,
        revision: ChatbotRevision,
        status: ChatbotLifecycleStatus,
        error: ChatbotError | None = None,
    ) -> ChatbotRevision:
        updated_revision = replace(
            revision,
            status=status,
            updated_at=datetime.now(UTC),
            error=error,
        )
        self._revisions[revision.revision_id] = updated_revision
        self._refresh_instance_status(revision.instance_id)
        return updated_revision

    def _refresh_instance_status(self, instance_id: str) -> None:
        instance = self._instances[instance_id]
        revisions = self.list_revisions(instance_id)
        latest = revisions[-1]
        if latest.status in {
            ChatbotLifecycleStatus.PENDING,
            ChatbotLifecycleStatus.RUNNING,
        }:
            status = ChatbotInstanceStatus.PREPARING
        elif latest.status in {
            ChatbotLifecycleStatus.COMPLETED,
            ChatbotLifecycleStatus.COMPLETED_WITH_WARNINGS,
        }:
            status = ChatbotInstanceStatus.PREPARED_AWAITING_ACCEPTANCE
        elif any(
            revision.status
            in {
                ChatbotLifecycleStatus.COMPLETED,
                ChatbotLifecycleStatus.COMPLETED_WITH_WARNINGS,
            }
            for revision in revisions[:-1]
        ):
            status = ChatbotInstanceStatus.PREPARED_AWAITING_ACCEPTANCE
        else:
            status = ChatbotInstanceStatus.FAILED
        self._instances[instance_id] = replace(
            instance,
            status=status,
            updated_at=datetime.now(UTC),
        )

    def _validate_transition(
        self,
        revision: ChatbotRevision,
        status: ChatbotLifecycleStatus,
    ) -> None:
        allowed = _ALLOWED_REVISION_TRANSITIONS.get(
            revision.status,
            frozenset(),
        )
        if status not in allowed:
            raise self._error(
                code=ChatbotErrorCode.INVALID_STATE_TRANSITION,
                operation="transition_revision",
                message=(
                    "Chatbot revision cannot transition from "
                    f"{revision.status.value} to {status.value}."
                ),
                instance_id=revision.instance_id,
                revision_id=revision.revision_id,
            )

    @staticmethod
    def _require_identifier(value: str, description: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ChatbotServiceError(
                ChatbotError(
                    code=ChatbotErrorCode.INVALID_REQUEST,
                    operation="validate_identity",
                    message=f"{description} cannot be empty.",
                )
            )

    @staticmethod
    def _error(
        code: ChatbotErrorCode,
        operation: str,
        message: str,
        instance_id: str | None = None,
        revision_id: str | None = None,
    ) -> ChatbotServiceError:
        return ChatbotServiceError(
            ChatbotError(
                code=code,
                operation=operation,
                message=message,
                instance_id=instance_id,
                revision_id=revision_id,
            )
        )
