"""Scoped Chatbot embedding generation and representation examination."""

from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
import math
from typing import Mapping

from project0.agents.chatbot.embedding_providers import EmbeddingProviderError
from project0.interfaces.chatbot_interfaces import (
    ChatbotEmbeddingProviderProtocol,
    ChatbotInstanceServiceProtocol,
)
from project0.models.chatbot_models import (
    ChatbotDocumentChunk,
    ChatbotError,
    ChatbotErrorCode,
    EmbeddingConfiguration,
    EmbeddingExamination,
    EmbeddingGenerationFailure,
    EmbeddingGenerationRequest,
    EmbeddingGenerationResult,
    EmbeddingGenerationStatus,
    EmbeddingInputType,
    EmbeddingNormalizationBehavior,
    EmbeddingProviderFailureCode,
    EmbeddingProviderRequest,
    EmbeddingRepresentation,
    QueryEmbeddingRequest,
)


class ChatbotEmbeddingService:
    """Generate validated representations while preserving scope provenance."""

    def __init__(
        self,
        instance_service: ChatbotInstanceServiceProtocol,
        provider: ChatbotEmbeddingProviderProtocol,
        configuration: EmbeddingConfiguration,
    ) -> None:
        self._instance_service = instance_service
        self._provider = provider
        self._configuration = configuration

    def generate_documents(
        self, request: EmbeddingGenerationRequest
    ) -> EmbeddingGenerationResult:
        """Embed all chunks in bounded batches and retain explicit failures."""

        self._instance_service.get_revision(
            request.instance_id, request.revision_id
        )
        representations: list[EmbeddingRepresentation] = []
        failures: list[EmbeddingGenerationFailure] = []
        duration = 0.0
        duration_available = False
        token_count = 0
        token_count_available = False
        expected_dimension: int | None = None
        chunks = request.chunks
        size = self._configuration.batch_size
        for start in range(0, len(chunks), size):
            batch = chunks[start : start + size]
            try:
                response = self._provider.embed(
                    EmbeddingProviderRequest(
                        inputs=tuple(chunk.text for chunk in batch),
                        input_type=EmbeddingInputType.DOCUMENT,
                        model_name=self._configuration.model_name,
                    )
                )
            except EmbeddingProviderError as error:
                failures.extend(self._provider_failures(batch, error))
                continue
            if response.duration_seconds is not None:
                duration += response.duration_seconds
                duration_available = True
            if response.input_token_count is not None:
                token_count += response.input_token_count
                token_count_available = True
            if len(response.vectors) != len(batch):
                error = EmbeddingProviderError(
                    EmbeddingProviderFailureCode.INVALID_RESPONSE,
                    "Embedding provider returned the wrong vector count.",
                )
                failures.extend(self._provider_failures(batch, error))
                continue
            for chunk, vector, original_norm in zip(
                batch,
                response.vectors,
                response.pre_normalization_l2_norms,
            ):
                validation_error, norm = self._validate_vector(
                    vector, expected_dimension
                )
                if validation_error:
                    failures.append(self._invalid_failure(chunk, validation_error))
                    continue
                expected_dimension = expected_dimension or len(vector)
                representations.append(
                    self._document_representation(
                        chunk,
                        vector,
                        norm,
                        response.normalization_behavior,
                        original_norm,
                    )
                )
        return self._result(
            request.request_id,
            request.instance_id,
            request.revision_id,
            representations,
            failures,
            duration if duration_available else None,
            token_count if token_count_available else None,
        )

    def generate_query(
        self, request: QueryEmbeddingRequest
    ) -> EmbeddingGenerationResult:
        """Generate one query representation in an existing revision scope."""

        self._instance_service.get_revision(
            request.instance_id, request.revision_id
        )
        try:
            response = self._provider.embed(
                EmbeddingProviderRequest(
                    inputs=(request.query,),
                    input_type=EmbeddingInputType.QUERY,
                    model_name=self._configuration.model_name,
                )
            )
            if len(response.vectors) != 1:
                raise EmbeddingProviderError(
                    EmbeddingProviderFailureCode.INVALID_RESPONSE,
                    "Embedding provider returned the wrong vector count.",
                )
            vector = response.vectors[0]
            validation_error, norm = self._validate_vector(vector, None)
            if validation_error:
                failure = EmbeddingGenerationFailure(
                    error=self._error(
                        ChatbotErrorCode.INVALID_EMBEDDING,
                        validation_error,
                        request.instance_id,
                        request.revision_id,
                    ),
                    source_text=request.query,
                )
                return self._result(
                    request.request_id,
                    request.instance_id,
                    request.revision_id,
                    [],
                    [failure],
                    response.duration_seconds,
                    response.input_token_count,
                )
            representation = EmbeddingRepresentation(
                representation_id=self._identifier(
                    request.instance_id,
                    request.revision_id,
                    self._configuration.model_name,
                    EmbeddingInputType.QUERY.value,
                    request.query,
                ),
                instance_id=request.instance_id,
                revision_id=request.revision_id,
                input_type=EmbeddingInputType.QUERY,
                model_name=self._configuration.model_name,
                vector=vector,
                source_text=request.query,
                normalized=self._is_normalized(norm),
                l2_norm=norm,
                provider_normalization_behavior=(
                    response.normalization_behavior
                ),
                pre_normalization_l2_norm=(
                    response.pre_normalization_l2_norms[0]
                ),
            )
            return self._result(
                request.request_id,
                request.instance_id,
                request.revision_id,
                [representation],
                [],
                response.duration_seconds,
                response.input_token_count,
            )
        except EmbeddingProviderError as error:
            failure = EmbeddingGenerationFailure(
                error=self._provider_error(
                    error, request.instance_id, request.revision_id
                ),
                source_text=request.query,
            )
            return self._result(
                request.request_id,
                request.instance_id,
                request.revision_id,
                [],
                [failure],
                None,
                None,
            )

    def examine(
        self, representation: EmbeddingRepresentation
    ) -> EmbeddingExamination:
        """Calculate inspectable statistics without changing the vector."""

        vector = representation.vector
        return EmbeddingExamination(
            representation_id=representation.representation_id,
            vector=vector,
            dimensionality=len(vector),
            minimum=min(vector),
            maximum=max(vector),
            mean=sum(vector) / len(vector),
            l2_norm=representation.l2_norm,
            normalized=representation.normalized,
            provider_normalization_behavior=(
                representation.provider_normalization_behavior
            ),
            pre_normalization_l2_norm=(
                representation.pre_normalization_l2_norm
            ),
            model_name=representation.model_name,
            source_text=representation.source_text,
            instance_id=representation.instance_id,
            revision_id=representation.revision_id,
            source_id=representation.source_id,
            document_id=representation.document_id,
            chunk_id=representation.chunk_id,
        )

    def export(
        self, representation: EmbeddingRepresentation
    ) -> Mapping[str, object]:
        """Return a JSON-compatible examination including every vector value."""

        exported = asdict(self.examine(representation))
        exported["vector"] = list(representation.vector)
        return exported

    def _document_representation(
        self,
        chunk: ChatbotDocumentChunk,
        vector: tuple[float, ...],
        norm: float,
        normalization_behavior: EmbeddingNormalizationBehavior,
        pre_normalization_l2_norm: float | None,
    ) -> EmbeddingRepresentation:
        return EmbeddingRepresentation(
            representation_id=self._identifier(
                chunk.instance_id,
                chunk.revision_id,
                chunk.source_id,
                chunk.document_id,
                chunk.chunk_id,
                self._configuration.model_name,
            ),
            instance_id=chunk.instance_id,
            revision_id=chunk.revision_id,
            input_type=EmbeddingInputType.DOCUMENT,
            model_name=self._configuration.model_name,
            vector=vector,
            source_text=chunk.text,
            normalized=self._is_normalized(norm),
            l2_norm=norm,
            provider_normalization_behavior=normalization_behavior,
            pre_normalization_l2_norm=pre_normalization_l2_norm,
            source_id=chunk.source_id,
            document_id=chunk.document_id,
            chunk_id=chunk.chunk_id,
            chunk_index=chunk.chunk_index,
        )

    def _validate_vector(
        self, vector: tuple[float, ...], expected_dimension: int | None
    ) -> tuple[str | None, float]:
        if not vector:
            return "Embedding vector is empty.", 0.0
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            for value in vector
        ):
            return "Embedding vector contains a non-numeric value.", 0.0
        if expected_dimension is not None and len(vector) != expected_dimension:
            return "Embedding dimensionality changed within the operation.", 0.0
        if any(not math.isfinite(value) for value in vector):
            return "Embedding vector contains a non-finite value.", 0.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            return "Embedding vector has a zero L2 norm.", norm
        return None, norm

    def _is_normalized(self, norm: float) -> bool:
        return abs(norm - 1.0) <= self._configuration.normalization_tolerance

    def _provider_failures(
        self,
        chunks: tuple[ChatbotDocumentChunk, ...],
        error: EmbeddingProviderError,
    ) -> list[EmbeddingGenerationFailure]:
        return [
            EmbeddingGenerationFailure(
                error=self._provider_error(
                    error, chunk.instance_id, chunk.revision_id
                ),
                source_text=chunk.text,
                source_id=chunk.source_id,
                document_id=chunk.document_id,
                chunk_id=chunk.chunk_id,
            )
            for chunk in chunks
        ]

    def _invalid_failure(
        self, chunk: ChatbotDocumentChunk, message: str
    ) -> EmbeddingGenerationFailure:
        return EmbeddingGenerationFailure(
            error=self._error(
                ChatbotErrorCode.INVALID_EMBEDDING,
                message,
                chunk.instance_id,
                chunk.revision_id,
            ),
            source_text=chunk.text,
            source_id=chunk.source_id,
            document_id=chunk.document_id,
            chunk_id=chunk.chunk_id,
        )

    def _provider_error(
        self, error: EmbeddingProviderError, instance_id: str, revision_id: str
    ) -> ChatbotError:
        code = (
            ChatbotErrorCode.EMBEDDING_CONTEXT_LIMIT
            if error.code is EmbeddingProviderFailureCode.CONTEXT_LIMIT
            else ChatbotErrorCode.EMBEDDING_PROVIDER_FAILURE
        )
        return self._error(
            code, str(error), instance_id, revision_id, error.retryable
        )

    @staticmethod
    def _error(
        code: ChatbotErrorCode,
        message: str,
        instance_id: str,
        revision_id: str,
        retryable: bool = False,
    ) -> ChatbotError:
        return ChatbotError(
            code=code,
            operation="generate_embeddings",
            message=message,
            retryable=retryable,
            instance_id=instance_id,
            revision_id=revision_id,
        )

    def _result(
        self,
        request_id: str,
        instance_id: str,
        revision_id: str,
        representations: list[EmbeddingRepresentation],
        failures: list[EmbeddingGenerationFailure],
        duration_seconds: float | None,
        input_token_count: int | None,
    ) -> EmbeddingGenerationResult:
        status = (
            EmbeddingGenerationStatus.PARTIAL
            if representations and failures
            else EmbeddingGenerationStatus.FAILED
            if failures
            else EmbeddingGenerationStatus.COMPLETED
        )
        return EmbeddingGenerationResult(
            request_id=request_id,
            instance_id=instance_id,
            revision_id=revision_id,
            model_name=self._configuration.model_name,
            status=status,
            representations=tuple(representations),
            failures=tuple(failures),
            duration_seconds=duration_seconds,
            input_token_count=input_token_count,
        )

    @staticmethod
    def _identifier(*parts: str) -> str:
        payload = "\0".join(parts).encode("utf-8")
        return f"embedding-{sha256(payload).hexdigest()}"
