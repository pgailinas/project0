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

from typing import Mapping, Protocol

from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotInstance,
    ChatbotLifecycleStatus,
    ChatbotRevision,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    DocumentProcessingRequest,
    DocumentProcessingResult,
    EmbeddingExamination,
    EmbeddingGenerationRequest,
    EmbeddingGenerationResult,
    EmbeddingProviderRequest,
    EmbeddingProviderResponse,
    EmbeddingRepresentation,
    QueryEmbeddingRequest,
    InferenceRequest,
    InferenceResult,
    RetrievalRequest,
    RetrievalResult,
    SourceAcquisitionRequest,
    SourceAcquisitionResult,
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


class ChatbotDocumentProcessingServiceProtocol(Protocol):
    """Interface for deterministic extraction and chunking."""

    def process(
        self,
        request: DocumentProcessingRequest,
    ) -> DocumentProcessingResult:
        """Extract, normalize, and chunk acquired source snapshots."""

        ...


class ChatbotEmbeddingProviderProtocol(Protocol):
    """Interface implemented by live and deterministic embedding providers."""

    def embed(
        self, request: EmbeddingProviderRequest
    ) -> EmbeddingProviderResponse:
        """Generate representations without truncating provider inputs."""

        ...


class ChatbotEmbeddingServiceProtocol(Protocol):
    """Interface for scoped generation and representation examination."""

    def generate_documents(
        self, request: EmbeddingGenerationRequest
    ) -> EmbeddingGenerationResult:
        """Embed processed document chunks in configurable batches."""

        ...

    def generate_query(
        self, request: QueryEmbeddingRequest
    ) -> EmbeddingGenerationResult:
        """Embed a query in one instance and revision scope."""

        ...

    def examine(
        self, representation: EmbeddingRepresentation
    ) -> EmbeddingExamination:
        """Return vector statistics and provenance."""

        ...

    def export(
        self, representation: EmbeddingRepresentation
    ) -> Mapping[str, object]:
        """Return a serializable representation examination."""

        ...


class ChatbotRetrievalServiceProtocol(Protocol):
    """Interface for semantic, lexical, and hybrid retrieval."""

    def retrieve(self, request: RetrievalRequest) -> RetrievalResult:
        """Rank revision-scoped chunks without altering representations."""

        ...


class ChatbotInferenceServiceProtocol(Protocol):
    """Interface for retrieval-only, source-grounded inference."""

    def infer(self, request: InferenceRequest) -> InferenceResult:
        """Retrieve, generate, assess support, and construct a final response."""

        ...
