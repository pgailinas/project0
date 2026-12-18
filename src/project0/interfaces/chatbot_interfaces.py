# ============================================================
# Project0 - Chatbot Agent Interfaces
#
# File: chatbot_interfaces.py
#
# Purpose:
#     Define foundational Chatbot Agent instance and revision
#     management contracts.
# ============================================================

from __future__ import annotations

from typing import Protocol

from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotInstance,
    ChatbotLifecycleStatus,
    ChatbotRevision,
    SourceAcquisitionRequest,
    SourceAcquisitionResult,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
)


class ChatbotInstanceServiceProtocol(Protocol):
    """Interface for chatbot instance and revision management."""

    def create_instance(
        self,
        request: CreateChatbotInstanceRequest,
    ) -> ChatbotInstance:
        """Create an independently identified chatbot instance."""

        ...
    def get_instance(self, instance_id: str) -> ChatbotInstance:
        """Return one chatbot instance or report a structured error."""

        ...

    def list_instances(self) -> tuple[ChatbotInstance, ...]:
        """Return chatbot instances in creation order."""

        ...

    def create_revision(
        self,
        request: CreateChatbotRevisionRequest,
    ) -> ChatbotRevision:
        """Create the next revision for a chatbot instance."""

        ...

    def get_revision(
        self,
        instance_id: str,
        revision_id: str,
    ) -> ChatbotRevision:
        """Return a revision owned by the specified instance."""

        ...

    def list_revisions(
        self,
        instance_id: str,
    ) -> tuple[ChatbotRevision, ...]:
        """Return revisions for one chatbot instance in sequence order."""

        ...

    def transition_revision(
        self,
        instance_id: str,
        revision_id: str,
        status: ChatbotLifecycleStatus,
    ) -> ChatbotRevision:
        """Apply one valid lifecycle transition to a revision."""

        ...

    def fail_revision(
        self,
        instance_id: str,
        revision_id: str,
        error: ChatbotError,
    ) -> ChatbotRevision:
        """Fail a revision while retaining its structured error."""

        ...


class ChatbotSourceAcquisitionServiceProtocol(Protocol):
    """Interface for bounded, read-only source acquisition."""

    def acquire(
        self,
        request: SourceAcquisitionRequest,
    ) -> SourceAcquisitionResult:
        """Acquire explicitly authorized sources for one revision."""

        ...
