"""Verify deterministic semantic, lexical, and hybrid retrieval."""

from dataclasses import replace
import math

import pytest

from project0.agents.chatbot.chatbot_instance_service import ChatbotInstanceService
from project0.agents.chatbot.retrieval_service import ChatbotRetrievalService
from project0.models.chatbot_models import (
    ChatbotDocumentChunk,
    ChatbotError,
    ChatbotErrorCode,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    EmbeddingGenerationFailure,
    EmbeddingGenerationResult,
    EmbeddingGenerationStatus,
    EmbeddingInputType,
    EmbeddingNormalizationBehavior,
    EmbeddingRepresentation,
    QueryEmbeddingRequest,
    RetrievalConfiguration,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalStatus,
    SemanticComparisonMetric,
)


def _scope() -> tuple[ChatbotInstanceService, str, str]:
    instances = ChatbotInstanceService()
    instance = instances.create_instance(CreateChatbotInstanceRequest(name="Test"))
    revision = instances.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )
    return instances, instance.instance_id, revision.revision_id


def _chunk(
    instance_id: str,
    revision_id: str,
    index: int,
    text: str,
) -> ChatbotDocumentChunk:
    return ChatbotDocumentChunk(
        chunk_id=f"chunk-{index}",
        document_id=f"document-{index}",
        instance_id=instance_id,
        revision_id=revision_id,
        source_id=f"source-{index}",
        chunk_index=index,
        text=text,
        start_offset=index * 100,
        end_offset=index * 100 + len(text),
        sections=(f"Section {index}",),
        page_numbers=(index + 1,),
    )


def _representation(
    instance_id: str,
    revision_id: str,
    chunk: ChatbotDocumentChunk | None,
    vector: tuple[float, ...],
    *,
    model_name: str = "nomic-embed-text",
) -> EmbeddingRepresentation:
    norm = math.sqrt(sum(value * value for value in vector))
    return EmbeddingRepresentation(
        representation_id=(
            f"representation-{chunk.chunk_id}" if chunk else "question"
        ),
        instance_id=instance_id,
        revision_id=revision_id,
        input_type=(
            EmbeddingInputType.DOCUMENT
            if chunk
            else EmbeddingInputType.QUERY
        ),
        model_name=model_name,
        vector=vector,
        source_text=chunk.text if chunk else "question",
        normalized=math.isclose(norm, 1.0),
        l2_norm=norm,
        provider_normalization_behavior=(
            EmbeddingNormalizationBehavior.UNKNOWN
        ),
        source_id=chunk.source_id if chunk else None,
        document_id=chunk.document_id if chunk else None,
        chunk_id=chunk.chunk_id if chunk else None,
        chunk_index=chunk.chunk_index if chunk else None,
    )


class _EmbeddingService:
    def __init__(
        self,
        query: EmbeddingRepresentation | None,
        failure: ChatbotError | None = None,
    ) -> None:
        self.query = query
        self.failure = failure

    def generate_query(
        self, request: QueryEmbeddingRequest
    ) -> EmbeddingGenerationResult:
        if self.query is not None:
            return EmbeddingGenerationResult(
                request_id=request.request_id,
                instance_id=request.instance_id,
                revision_id=request.revision_id,
                model_name=self.query.model_name,
                status=EmbeddingGenerationStatus.COMPLETED,
                representations=(self.query,),
                duration_seconds=0.25,
            )
        assert self.failure is not None
        return EmbeddingGenerationResult(
            request_id=request.request_id,
            instance_id=request.instance_id,
            revision_id=request.revision_id,
            model_name="nomic-embed-text",
            status=EmbeddingGenerationStatus.FAILED,
            failures=(
                EmbeddingGenerationFailure(
                    error=self.failure,
                    source_text=request.query,
                ),
            ),
        )


@pytest.mark.parametrize(
    ("metric", "vectors", "expected"),
    (
        (
            SemanticComparisonMetric.COSINE,
            ((10.0, 0.0), (1.0, 1.0)),
            ("chunk-0", "chunk-1"),
        ),
        (
            SemanticComparisonMetric.DOT_PRODUCT,
            ((2.0, 0.0), (1.0, 1.0)),
            ("chunk-0", "chunk-1"),
        ),
        (
            SemanticComparisonMetric.EUCLIDEAN,
            ((3.0, 0.0), (1.0, 0.5)),
            ("chunk-1", "chunk-0"),
        ),
    ),
)
def test_semantic_metrics_rank_preserved_vectors(
    metric: SemanticComparisonMetric,
    vectors: tuple[tuple[float, ...], ...],
    expected: tuple[str, ...],
) -> None:
    """Support cosine, dot product, and Euclidean comparison independently."""

    instances, instance_id, revision_id = _scope()
    chunks = (
        _chunk(instance_id, revision_id, 0, "first"),
        _chunk(instance_id, revision_id, 1, "second"),
    )
    query = _representation(instance_id, revision_id, None, (1.0, 0.0))
    representations = tuple(
        _representation(instance_id, revision_id, chunk, vector)
        for chunk, vector in zip(chunks, vectors)
    )
    service = ChatbotRetrievalService(
        instances, _EmbeddingService(query)
    )

    result = service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "question",
            chunks,
            representations,
            RetrievalConfiguration(
                method=RetrievalMethod.SEMANTIC,
                semantic_metric=metric,
                top_k=2,
                candidate_pool_size=2,
            ),
        )
    )

    assert result.status is RetrievalStatus.COMPLETED
    assert tuple(match.chunk.chunk_id for match in result.matches) == expected
    assert result.matches[0].representation_l2_norm is not None
    assert result.matches[0].chunk.sections
    assert result.matches[0].chunk.page_numbers
    assert result.diagnostics.query_embedding_duration_seconds == 0.25


def test_cosine_handles_unnormalized_vectors_without_changing_them() -> None:
    """Use magnitudes in cosine calculation while retaining source values."""

    instances, instance_id, revision_id = _scope()
    chunk = _chunk(instance_id, revision_id, 0, "magnitude")
    representation = _representation(
        instance_id, revision_id, chunk, (3.0, 4.0)
    )
    query = _representation(instance_id, revision_id, None, (6.0, 8.0))
    service = ChatbotRetrievalService(instances, _EmbeddingService(query))

    result = service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "question",
            (chunk,),
            (representation,),
            RetrievalConfiguration(
                method=RetrievalMethod.SEMANTIC,
                top_k=1,
                candidate_pool_size=1,
            ),
        )
    )

    assert result.matches[0].semantic_score == pytest.approx(1.0)
    assert representation.vector == (3.0, 4.0)
    assert representation.l2_norm == 5.0


def test_bm25_tokenizes_technical_identifiers_and_breaks_ties() -> None:
    """Rank technical tokens deterministically without embedding candidates."""

    instances, instance_id, revision_id = _scope()
    chunks = (
        _chunk(instance_id, revision_id, 0, "Call project0.api/embed now"),
        _chunk(instance_id, revision_id, 1, "Use project0.api/embed later"),
        _chunk(instance_id, revision_id, 2, "Unrelated material"),
    )
    service = ChatbotRetrievalService(instances, _EmbeddingService(None))

    result = service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "project0.api/embed",
            chunks,
            configuration=RetrievalConfiguration(
                method=RetrievalMethod.LEXICAL,
                top_k=2,
                candidate_pool_size=3,
            ),
        )
    )

    assert result.status is RetrievalStatus.COMPLETED
    assert tuple(match.chunk.chunk_id for match in result.matches) == (
        "chunk-0",
        "chunk-1",
    )
    assert all(match.semantic_score is None for match in result.matches)
    assert result.diagnostics.lexical_candidate_count == 2
    assert service._tokens("foo_bar C++ std::vector") == (
        "foo_bar",
        "c++",
        "std::vector",
    )


def test_hybrid_uses_rrf_component_ranks_not_raw_scores() -> None:
    """Fuse incompatible component scores through reciprocal ranks."""

    instances, instance_id, revision_id = _scope()
    chunks = (
        _chunk(instance_id, revision_id, 0, "generic text"),
        _chunk(instance_id, revision_id, 1, "target target target"),
    )
    query = _representation(instance_id, revision_id, None, (1.0, 0.0))
    representations = (
        _representation(instance_id, revision_id, chunks[0], (1.0, 0.0)),
        _representation(instance_id, revision_id, chunks[1], (0.0, 1.0)),
    )
    service = ChatbotRetrievalService(instances, _EmbeddingService(query))

    result = service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "target",
            chunks,
            representations,
            RetrievalConfiguration(
                method=RetrievalMethod.HYBRID,
                top_k=2,
                candidate_pool_size=2,
                rrf_k=10,
            ),
        )
    )

    assert result.status is RetrievalStatus.COMPLETED
    assert result.diagnostics.semantic_ranking == ("chunk-0", "chunk-1")
    assert result.diagnostics.lexical_ranking == ("chunk-1",)
    assert result.matches[0].chunk.chunk_id == "chunk-1"
    assert result.matches[0].semantic_rank == 2
    assert result.matches[0].lexical_rank == 1


def test_invalid_representations_are_reported_as_partial() -> None:
    """Retain valid candidates while reporting model, dimension, and values."""

    instances, instance_id, revision_id = _scope()
    chunks = (
        _chunk(instance_id, revision_id, 0, "valid"),
        _chunk(instance_id, revision_id, 1, "wrong model"),
        _chunk(instance_id, revision_id, 2, "wrong dimension"),
        _chunk(instance_id, revision_id, 3, "nonfinite"),
    )
    query = _representation(instance_id, revision_id, None, (1.0, 0.0))
    representations = (
        _representation(instance_id, revision_id, chunks[0], (1.0, 0.0)),
        _representation(
            instance_id,
            revision_id,
            chunks[1],
            (1.0, 0.0),
            model_name="different-model",
        ),
        _representation(
            instance_id,
            revision_id,
            chunks[2],
            (1.0, 0.0, 0.0),
        ),
        replace(
            _representation(
                instance_id,
                revision_id,
                chunks[3],
                (1.0, 0.0),
            ),
            vector=(math.nan, 0.0),
        ),
    )
    service = ChatbotRetrievalService(instances, _EmbeddingService(query))

    result = service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "question",
            chunks,
            representations,
            RetrievalConfiguration(
                method=RetrievalMethod.SEMANTIC,
                top_k=1,
                candidate_pool_size=2,
            ),
        )
    )

    assert result.status is RetrievalStatus.PARTIAL
    assert result.matches[0].chunk == chunks[0]
    assert len(result.failures) == 3
    assert all(
        failure.error.code is ChatbotErrorCode.INCOMPATIBLE_REPRESENTATION
        for failure in result.failures
    )


def test_empty_collection_and_provider_failure_are_structured() -> None:
    """Report empty input and query embedding failure without substitution."""

    instances, instance_id, revision_id = _scope()
    empty_service = ChatbotRetrievalService(instances, _EmbeddingService(None))
    empty = empty_service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "question",
            (),
            configuration=RetrievalConfiguration(method=RetrievalMethod.LEXICAL),
        )
    )
    no_match_chunk = _chunk(instance_id, revision_id, 0, "unrelated")
    no_results = empty_service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "absent-term",
            (no_match_chunk,),
            configuration=RetrievalConfiguration(
                method=RetrievalMethod.LEXICAL,
                top_k=1,
                candidate_pool_size=1,
            ),
        )
    )
    provider_error = ChatbotError(
        code=ChatbotErrorCode.EMBEDDING_PROVIDER_FAILURE,
        operation="generate_embeddings",
        message="provider unavailable",
        instance_id=instance_id,
        revision_id=revision_id,
    )
    chunk = _chunk(instance_id, revision_id, 0, "question")
    representation = _representation(
        instance_id, revision_id, chunk, (1.0, 0.0)
    )
    failed = ChatbotRetrievalService(
        instances, _EmbeddingService(None, provider_error)
    ).retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "question",
            (chunk,),
            (representation,),
            RetrievalConfiguration(
                method=RetrievalMethod.HYBRID,
                top_k=1,
                candidate_pool_size=1,
            ),
        )
    )

    assert empty.status is RetrievalStatus.FAILED
    assert empty.failures[0].error.code is ChatbotErrorCode.EMPTY_RETRIEVAL_COLLECTION
    assert no_results.status is RetrievalStatus.NO_RESULTS
    assert no_results.failures[0].error.code is ChatbotErrorCode.NO_RETRIEVAL_RESULTS
    assert failed.status is RetrievalStatus.FAILED
    assert failed.matches == ()
    assert failed.failures[0].error.code is ChatbotErrorCode.EMBEDDING_PROVIDER_FAILURE


def test_configuration_and_instance_isolation_validation() -> None:
    """Validate retrieval bounds and reject cross-instance ownership."""

    defaults = RetrievalConfiguration()
    assert defaults.method is RetrievalMethod.HYBRID
    assert defaults.semantic_metric is SemanticComparisonMetric.COSINE
    assert defaults.top_k == 5
    assert defaults.candidate_pool_size == 20
    with pytest.raises(ValueError):
        RetrievalConfiguration(top_k=3, candidate_pool_size=2)

    instances, instance_id, revision_id = _scope()
    other = instances.create_instance(CreateChatbotInstanceRequest(name="Other"))
    other_revision = instances.create_revision(
        CreateChatbotRevisionRequest(instance_id=other.instance_id)
    )
    chunk = _chunk(other.instance_id, other_revision.revision_id, 0, "text")
    service = ChatbotRetrievalService(instances, _EmbeddingService(None))
    result = service.retrieve(
        RetrievalRequest(
            instance_id,
            revision_id,
            "text",
            (chunk,),
            configuration=RetrievalConfiguration(
                method=RetrievalMethod.LEXICAL,
                top_k=1,
                candidate_pool_size=1,
            ),
        )
    )

    assert result.status is RetrievalStatus.FAILED
    assert result.failures[0].error.code is ChatbotErrorCode.IDENTITY_MISMATCH
