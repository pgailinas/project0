"""Verify scoped embedding generation and representation examination."""

import math

from project0.agents.chatbot.chatbot_instance_service import (
    ChatbotInstanceService,
    ChatbotServiceError,
)
from project0.agents.chatbot.embedding_providers import (
    DeterministicStubEmbeddingProvider,
    EmbeddingProviderError,
)
from project0.agents.chatbot.embedding_service import ChatbotEmbeddingService
from project0.models.chatbot_models import (
    ChatbotDocumentChunk,
    ChatbotErrorCode,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    EmbeddingConfiguration,
    EmbeddingGenerationRequest,
    EmbeddingGenerationStatus,
    EmbeddingNormalizationBehavior,
    EmbeddingProviderFailureCode,
    EmbeddingProviderRequest,
    EmbeddingProviderResponse,
    QueryEmbeddingRequest,
)


def _scope() -> tuple[ChatbotInstanceService, str, str]:
    instances = ChatbotInstanceService()
    instance = instances.create_instance(CreateChatbotInstanceRequest(name="Test"))
    revision = instances.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )
    return instances, instance.instance_id, revision.revision_id


def _chunk(instance_id: str, revision_id: str, index: int) -> ChatbotDocumentChunk:
    text = f"chunk text {index}"
    return ChatbotDocumentChunk(
        chunk_id=f"chunk-{index}",
        document_id="document-1",
        instance_id=instance_id,
        revision_id=revision_id,
        source_id="source-1",
        chunk_index=index,
        text=text,
        start_offset=index * len(text),
        end_offset=(index + 1) * len(text),
    )


def test_batches_chunks_and_preserves_complete_provenance() -> None:
    """Batch provider calls and retain all ownership and source identities."""

    instances, instance_id, revision_id = _scope()
    config = EmbeddingConfiguration(model_name="deterministic-stub", batch_size=2)

    class RecordingProvider(DeterministicStubEmbeddingProvider):
        def __init__(self) -> None:
            super().__init__(config, dimensionality=4)
            self.batch_sizes: list[int] = []

        def embed(
            self, request: EmbeddingProviderRequest
        ) -> EmbeddingProviderResponse:
            self.batch_sizes.append(len(request.inputs))
            return super().embed(request)

    provider = RecordingProvider()
    service = ChatbotEmbeddingService(instances, provider, config)
    chunks = tuple(_chunk(instance_id, revision_id, index) for index in range(3))
    first = service.generate_documents(
        EmbeddingGenerationRequest(instance_id, revision_id, chunks)
    )
    second = service.generate_documents(
        EmbeddingGenerationRequest(instance_id, revision_id, chunks)
    )

    representation = first.representations[0]
    assert first.status is EmbeddingGenerationStatus.COMPLETED
    assert provider.batch_sizes[:2] == [2, 1]
    assert (representation.instance_id, representation.revision_id) == (
        instance_id,
        revision_id,
    )
    assert (representation.source_id, representation.document_id) == (
        "source-1",
        "document-1",
    )
    assert representation.chunk_id == "chunk-0"
    assert (
        representation.representation_id
        == second.representations[0].representation_id
    )


def test_reports_partial_generation_and_context_failure() -> None:
    """Retain successful batches while explicitly reporting an overlong batch."""

    instances, instance_id, revision_id = _scope()
    config = EmbeddingConfiguration(model_name="controlled", batch_size=1)

    class Provider:
        def embed(
            self, request: EmbeddingProviderRequest
        ) -> EmbeddingProviderResponse:
            if request.inputs[0].endswith("0"):
                raise EmbeddingProviderError(
                    EmbeddingProviderFailureCode.CONTEXT_LIMIT,
                    "Context limit exceeded; input was not truncated.",
                )
            return EmbeddingProviderResponse(
                model_name="controlled", vectors=((1.0, 0.0),)
            )

    result = ChatbotEmbeddingService(instances, Provider(), config).generate_documents(
        EmbeddingGenerationRequest(
            instance_id,
            revision_id,
            (
                _chunk(instance_id, revision_id, 0),
                _chunk(instance_id, revision_id, 1),
            ),
        )
    )

    assert result.status is EmbeddingGenerationStatus.PARTIAL
    assert result.failures[0].error.code is ChatbotErrorCode.EMBEDDING_CONTEXT_LIMIT
    assert result.representations[0].chunk_id == "chunk-1"


def test_rejects_nonfinite_zero_and_inconsistent_vectors() -> None:
    """Do not emit invalid or dimensionally inconsistent representations."""

    instances, instance_id, revision_id = _scope()
    config = EmbeddingConfiguration(model_name="invalid", batch_size=4)

    class Provider:
        def embed(
            self, request: EmbeddingProviderRequest
        ) -> EmbeddingProviderResponse:
            del request
            return EmbeddingProviderResponse(
                model_name="invalid",
                vectors=(
                    (1.0, 0.0),
                    (math.inf, 0.0),
                    (0.0, 0.0),
                    (1.0, 0.0, 0.0),
                ),
            )

    chunks = tuple(_chunk(instance_id, revision_id, index) for index in range(4))
    result = ChatbotEmbeddingService(instances, Provider(), config).generate_documents(
        EmbeddingGenerationRequest(instance_id, revision_id, chunks)
    )

    assert result.status is EmbeddingGenerationStatus.PARTIAL
    assert len(result.representations) == 1
    assert len(result.failures) == 3
    assert all(
        failure.error.code is ChatbotErrorCode.INVALID_EMBEDDING
        for failure in result.failures
    )


def test_query_examination_and_export_include_values_and_source_text() -> None:
    """Expose query vector statistics, identity, text, and individual values."""

    instances, instance_id, revision_id = _scope()
    config = EmbeddingConfiguration(model_name="deterministic-stub")
    service = ChatbotEmbeddingService(
        instances,
        DeterministicStubEmbeddingProvider(config, dimensionality=6),
        config,
    )
    result = service.generate_query(
        QueryEmbeddingRequest(instance_id, revision_id, "What is represented?")
    )
    representation = result.representations[0]
    examination = service.examine(representation)
    exported = service.export(representation)

    assert result.status is EmbeddingGenerationStatus.COMPLETED
    assert examination.dimensionality == 6
    assert examination.l2_norm > 0
    assert examination.normalized
    assert examination.l2_norm == representation.l2_norm
    assert examination.pre_normalization_l2_norm is not None
    assert (
        examination.provider_normalization_behavior
        is EmbeddingNormalizationBehavior.RETURNS_NORMALIZED
    )
    assert examination.source_text == "What is represented?"
    assert exported["vector"] == list(representation.vector)
    assert exported["model_name"] == "deterministic-stub"


def test_preserves_valid_unnormalized_vector_and_magnitude() -> None:
    """Retain non-unit values and distinguish unknown original magnitude."""

    instances, instance_id, revision_id = _scope()
    config = EmbeddingConfiguration(
        model_name="unnormalized",
        provider_normalization_behavior=(
            EmbeddingNormalizationBehavior.MAY_RETURN_UNNORMALIZED
        ),
    )

    class Provider:
        def embed(
            self, request: EmbeddingProviderRequest
        ) -> EmbeddingProviderResponse:
            del request
            return EmbeddingProviderResponse(
                model_name="unnormalized",
                vectors=((3.0, 4.0),),
                normalization_behavior=(
                    EmbeddingNormalizationBehavior.MAY_RETURN_UNNORMALIZED
                ),
            )

    service = ChatbotEmbeddingService(instances, Provider(), config)
    result = service.generate_documents(
        EmbeddingGenerationRequest(
            instance_id,
            revision_id,
            (_chunk(instance_id, revision_id, 0),),
        )
    )
    representation = result.representations[0]
    examination = service.examine(representation)
    exported = service.export(representation)

    assert result.status is EmbeddingGenerationStatus.COMPLETED
    assert representation.vector == (3.0, 4.0)
    assert representation.l2_norm == 5.0
    assert not representation.normalized
    assert representation.pre_normalization_l2_norm is None
    assert examination.vector == (3.0, 4.0)
    assert examination.l2_norm == 5.0
    assert examination.pre_normalization_l2_norm is None
    assert exported["vector"] == [3.0, 4.0]
    assert exported["l2_norm"] == 5.0
    assert exported["pre_normalization_l2_norm"] is None
    assert (
        examination.provider_normalization_behavior
        is EmbeddingNormalizationBehavior.MAY_RETURN_UNNORMALIZED
    )


def test_query_generation_enforces_instance_revision_isolation() -> None:
    """Reject a revision belonging to another chatbot instance."""

    instances, instance_id, _ = _scope()
    other = instances.create_instance(CreateChatbotInstanceRequest(name="Other"))
    other_revision = instances.create_revision(
        CreateChatbotRevisionRequest(instance_id=other.instance_id)
    )
    config = EmbeddingConfiguration(model_name="deterministic-stub")
    service = ChatbotEmbeddingService(
        instances,
        DeterministicStubEmbeddingProvider(config),
        config,
    )

    try:
        service.generate_query(
            QueryEmbeddingRequest(
                instance_id,
                other_revision.revision_id,
                "isolated query",
            )
        )
    except ChatbotServiceError as error:
        assert error.error.code is ChatbotErrorCode.IDENTITY_MISMATCH
    else:
        raise AssertionError("Cross-instance revision was accepted.")
