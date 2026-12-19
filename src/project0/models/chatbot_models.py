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
import math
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
    UNSUPPORTED_DOCUMENT_FORMAT = "unsupported_document_format"
    DOCUMENT_EXTRACTION_FAILED = "document_extraction_failed"
    EMPTY_DOCUMENT = "empty_document"
    EMBEDDING_CONTEXT_LIMIT = "embedding_context_limit"
    EMBEDDING_PROVIDER_FAILURE = "embedding_provider_failure"
    INVALID_EMBEDDING = "invalid_embedding"
    EMPTY_RETRIEVAL_COLLECTION = "empty_retrieval_collection"
    NO_RETRIEVAL_RESULTS = "no_retrieval_results"
    INCOMPATIBLE_REPRESENTATION = "incompatible_representation"
    RETRIEVAL_FAILED = "retrieval_failed"
    INFERENCE_NOT_ELIGIBLE = "inference_not_eligible"
    INFERENCE_CONTEXT_LIMIT = "inference_context_limit"
    REASONING_PROVIDER_FAILURE = "reasoning_provider_failure"
    MALFORMED_MODEL_RESPONSE = "malformed_model_response"
    INVALID_SOURCE_REFERENCE = "invalid_source_reference"
    SUPPORT_ASSESSMENT_FAILED = "support_assessment_failed"


class ChatbotSourceType(StrEnum):
    """Supported authoritative source location types."""

    LOCAL_DOCUMENT = "local_document"
    DOCUMENT_DIRECTORY = "document_directory"
    WEB_PAGE = "web_page"
    WEBSITE = "website"
    REPOSITORY = "repository"
    REPOSITORY_DIRECTORY = "repository_directory"


class SourceAcquisitionStatus(StrEnum):
    """Aggregate outcomes for one source acquisition request."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ChatbotDocumentFormat(StrEnum):
    """Document formats supported by the processing service."""

    MARKDOWN = "markdown"
    TEXT = "text"
    HTML = "html"
    PDF = "pdf"


class DocumentProcessingStatus(StrEnum):
    """Aggregate outcomes for one document processing request."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class EmbeddingInputType(StrEnum):
    """Semantic purpose assigned to embedding input text."""

    DOCUMENT = "document"
    QUERY = "query"


class EmbeddingGenerationStatus(StrEnum):
    """Aggregate outcomes for one embedding generation request."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class EmbeddingProviderFailureCode(StrEnum):
    """Failures exposed by an embedding provider implementation."""

    CONTEXT_LIMIT = "context_limit"
    REQUEST_FAILED = "request_failed"
    INVALID_RESPONSE = "invalid_response"


class EmbeddingNormalizationBehavior(StrEnum):
    """Provider-declared behavior without imposing a similarity metric."""

    UNKNOWN = "unknown"
    RETURNS_NORMALIZED = "returns_normalized"
    MAY_RETURN_UNNORMALIZED = "may_return_unnormalized"


class RetrievalMethod(StrEnum):
    """Independently selectable retrieval strategies."""

    SEMANTIC = "semantic"
    LEXICAL = "lexical"
    HYBRID = "hybrid"


class SemanticComparisonMetric(StrEnum):
    """Supported comparisons over preserved embedding vectors."""

    COSINE = "cosine"
    DOT_PRODUCT = "dot_product"
    EUCLIDEAN = "euclidean"


class RetrievalStatus(StrEnum):
    """Aggregate semantic retrieval outcomes."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    NO_RESULTS = "no_results"
    FAILED = "failed"


class InferenceStatus(StrEnum):
    """Aggregate outcomes for retrieval-only inference."""

    COMPLETED = "completed"
    COMPLETED_WITH_LIMITATIONS = "completed_with_limitations"
    FAILED = "failed"


class AnswerSupportClassification(StrEnum):
    """Evidence-support classifications, independent of retrieval relevance."""

    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    UNSUPPORTED = "unsupported"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    ASSESSMENT_UNAVAILABLE = "assessment_unavailable"


class InferenceDisposition(StrEnum):
    """How the validated generated response is presented to the caller."""

    ANSWERED = "answered"
    LIMITED = "limited"
    WITHHELD = "withheld"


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
class DocumentProcessingConfig:
    """Deterministic character-based chunking configuration."""

    maximum_chunk_characters: int = 2000
    overlap_characters: int = 200

    def __post_init__(self) -> None:
        if self.maximum_chunk_characters < 1:
            raise ValueError("Maximum chunk characters must be positive.")
        if self.overlap_characters < 0:
            raise ValueError("Chunk overlap cannot be negative.")
        if self.overlap_characters >= self.maximum_chunk_characters:
            raise ValueError(
                "Chunk overlap must be smaller than the maximum chunk size."
            )


@dataclass(frozen=True, slots=True)
class DocumentProvenanceSpan:
    """Location metadata for a range of normalized document text."""

    start_offset: int
    end_offset: int
    section: str | None = None
    page_number: int | None = None

    def __post_init__(self) -> None:
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("Document provenance span is invalid.")
        if self.page_number is not None and self.page_number < 1:
            raise ValueError("Document page number must be positive.")


@dataclass(frozen=True, slots=True)
class ProcessedChatbotDocument:
    """Normalized text extracted from one acquired source snapshot."""

    document_id: str
    instance_id: str
    revision_id: str
    source_id: str
    source_content_sha256: str
    document_format: ChatbotDocumentFormat
    normalized_text: str
    normalized_content_sha256: str
    provenance_spans: tuple[DocumentProvenanceSpan, ...]

    def __post_init__(self) -> None:
        _require_nonblank(self.document_id, "Document identifier")
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.source_id, "Source identifier")
        _require_nonblank(self.normalized_text, "Normalized document text")
        if len(self.source_content_sha256) != 64:
            raise ValueError("Source content hash must be a SHA-256 digest.")
        if len(self.normalized_content_sha256) != 64:
            raise ValueError("Normalized content hash must be a SHA-256 digest.")
        if not self.provenance_spans:
            raise ValueError("Processed document requires provenance spans.")


@dataclass(frozen=True, slots=True)
class ChatbotDocumentChunk:
    """One bounded document range with source provenance."""

    chunk_id: str
    document_id: str
    instance_id: str
    revision_id: str
    source_id: str
    chunk_index: int
    text: str
    start_offset: int
    end_offset: int
    sections: tuple[str, ...] = ()
    page_numbers: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _require_nonblank(self.chunk_id, "Chunk identifier")
        _require_nonblank(self.document_id, "Document identifier")
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.source_id, "Source identifier")
        _require_nonblank(self.text, "Chunk text")
        if self.chunk_index < 0:
            raise ValueError("Chunk index cannot be negative.")
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("Chunk text offsets are invalid.")


@dataclass(frozen=True, slots=True)
class DocumentProcessingRequest:
    """Request to process acquired snapshots for one chatbot revision."""

    instance_id: str
    revision_id: str
    snapshots: tuple[ChatbotSourceSnapshot, ...]
    config: DocumentProcessingConfig = field(
        default_factory=DocumentProcessingConfig
    )
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.request_id, "Request identifier")
        if not self.snapshots:
            raise ValueError("At least one source snapshot is required.")
        for snapshot in self.snapshots:
            if (
                snapshot.instance_id != self.instance_id
                or snapshot.revision_id != self.revision_id
            ):
                raise ValueError(
                    "Source snapshot identity does not match the request."
                )


@dataclass(frozen=True, slots=True)
class DocumentProcessingFailure:
    """One acquired source that could not be processed."""

    source_id: str
    error: ChatbotError

    def __post_init__(self) -> None:
        _require_nonblank(self.source_id, "Source identifier")


@dataclass(frozen=True, slots=True)
class DocumentProcessingResult:
    """Processed documents, chunks, and explicit failures."""

    request_id: str
    instance_id: str
    revision_id: str
    status: DocumentProcessingStatus
    documents: tuple[ProcessedChatbotDocument, ...] = ()
    chunks: tuple[ChatbotDocumentChunk, ...] = ()
    failures: tuple[DocumentProcessingFailure, ...] = ()
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        _require_nonblank(self.request_id, "Request identifier")
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        if self.status is DocumentProcessingStatus.COMPLETED and self.failures:
            raise ValueError(
                "Completed document processing cannot contain failures."
            )
        if self.status is DocumentProcessingStatus.PARTIAL and (
            not self.documents or not self.failures
        ):
            raise ValueError(
                "Partial document processing requires outputs and failures."
            )
        if self.status is DocumentProcessingStatus.FAILED:
            if self.documents or self.chunks:
                raise ValueError(
                    "Failed document processing cannot contain outputs."
                )
            if not self.failures:
                raise ValueError(
                    "Failed document processing requires failures."
                )


@dataclass(frozen=True, slots=True)
class EmbeddingConfiguration:
    """Runtime configuration for embedding generation."""

    model_name: str = "nomic-embed-text"
    endpoint_url: str = "http://127.0.0.1:11434/api/embed"
    timeout_seconds: float = 120.0
    batch_size: int = 32
    normalization_tolerance: float = 1e-6
    provider_normalization_behavior: EmbeddingNormalizationBehavior = (
        EmbeddingNormalizationBehavior.UNKNOWN
    )

    def __post_init__(self) -> None:
        _require_nonblank(self.model_name, "Embedding model name")
        _require_nonblank(self.endpoint_url, "Embedding endpoint URL")
        if self.timeout_seconds <= 0:
            raise ValueError("Embedding timeout must be positive.")
        if self.batch_size < 1:
            raise ValueError("Embedding batch size must be positive.")
        if self.normalization_tolerance < 0:
            raise ValueError("Normalization tolerance cannot be negative.")


@dataclass(frozen=True, slots=True)
class EmbeddingProviderRequest:
    """One provider call for purpose-specific embedding inputs."""

    inputs: tuple[str, ...]
    input_type: EmbeddingInputType
    model_name: str

    def __post_init__(self) -> None:
        _require_nonblank(self.model_name, "Embedding model name")
        if not self.inputs:
            raise ValueError("At least one embedding input is required.")
        for input_text in self.inputs:
            _require_nonblank(input_text, "Embedding input")


@dataclass(frozen=True, slots=True)
class EmbeddingProviderResponse:
    """Vectors and available execution metadata returned by a provider."""

    model_name: str
    vectors: tuple[tuple[float, ...], ...]
    normalization_behavior: EmbeddingNormalizationBehavior = (
        EmbeddingNormalizationBehavior.UNKNOWN
    )
    pre_normalization_l2_norms: tuple[float | None, ...] = ()
    duration_seconds: float | None = None
    input_token_count: int | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_nonblank(self.model_name, "Embedding model name")
        if self.duration_seconds is not None and self.duration_seconds < 0:
            raise ValueError("Embedding duration cannot be negative.")
        if self.input_token_count is not None and self.input_token_count < 0:
            raise ValueError("Embedding token count cannot be negative.")
        if not self.pre_normalization_l2_norms:
            object.__setattr__(
                self,
                "pre_normalization_l2_norms",
                (None,) * len(self.vectors),
            )
        elif len(self.pre_normalization_l2_norms) != len(self.vectors):
            raise ValueError(
                "Pre-normalization norms must align with provider vectors."
            )
        for norm in self.pre_normalization_l2_norms:
            if norm is not None and (norm <= 0 or not math.isfinite(norm)):
                raise ValueError(
                    "Pre-normalization norms must be finite and positive."
                )
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True, slots=True)
class EmbeddingGenerationRequest:
    """Request to embed processed chunks for one chatbot revision."""

    instance_id: str
    revision_id: str
    chunks: tuple[ChatbotDocumentChunk, ...]
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.request_id, "Request identifier")
        if not self.chunks:
            raise ValueError("At least one document chunk is required.")
        for chunk in self.chunks:
            if (chunk.instance_id, chunk.revision_id) != (
                self.instance_id,
                self.revision_id,
            ):
                raise ValueError("Document chunk identity does not match request.")


@dataclass(frozen=True, slots=True)
class QueryEmbeddingRequest:
    """Request to embed a query within one chatbot revision scope."""

    instance_id: str
    revision_id: str
    query: str
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.query, "Embedding query")
        _require_nonblank(self.request_id, "Request identifier")


@dataclass(frozen=True, slots=True)
class EmbeddingRepresentation:
    """Validated vector with complete scope and input provenance."""

    representation_id: str
    instance_id: str
    revision_id: str
    input_type: EmbeddingInputType
    model_name: str
    vector: tuple[float, ...]
    source_text: str
    normalized: bool
    l2_norm: float
    provider_normalization_behavior: EmbeddingNormalizationBehavior
    pre_normalization_l2_norm: float | None = None
    source_id: str | None = None
    document_id: str | None = None
    chunk_id: str | None = None
    chunk_index: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        _require_nonblank(self.representation_id, "Representation identifier")
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.model_name, "Embedding model name")
        _require_nonblank(self.source_text, "Embedding source text")
        if not self.vector:
            raise ValueError("Embedding vector cannot be empty.")
        if self.l2_norm <= 0 or not math.isfinite(self.l2_norm):
            raise ValueError("Embedding L2 norm must be finite and positive.")
        if (
            self.pre_normalization_l2_norm is not None
            and (
                self.pre_normalization_l2_norm <= 0
                or not math.isfinite(self.pre_normalization_l2_norm)
            )
        ):
            raise ValueError(
                "Pre-normalization L2 norm must be finite and positive."
            )
        if self.input_type is EmbeddingInputType.DOCUMENT:
            if not self.source_id or not self.document_id or not self.chunk_id:
                raise ValueError("Document embedding requires source provenance.")
            if self.chunk_index is None or self.chunk_index < 0:
                raise ValueError("Document embedding requires a chunk index.")

    @property
    def dimensionality(self) -> int:
        """Return vector dimensionality without provider assumptions."""

        return len(self.vector)


@dataclass(frozen=True, slots=True)
class EmbeddingGenerationFailure:
    """One input for which no valid representation was generated."""

    error: ChatbotError
    source_text: str
    source_id: str | None = None
    document_id: str | None = None
    chunk_id: str | None = None


@dataclass(frozen=True, slots=True)
class EmbeddingGenerationResult:
    """Representations and explicit failures from an embedding operation."""

    request_id: str
    instance_id: str
    revision_id: str
    model_name: str
    status: EmbeddingGenerationStatus
    representations: tuple[EmbeddingRepresentation, ...] = ()
    failures: tuple[EmbeddingGenerationFailure, ...] = ()
    duration_seconds: float | None = None
    input_token_count: int | None = None
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        for value, description in (
            (self.request_id, "Request identifier"),
            (self.instance_id, "Chatbot instance identifier"),
            (self.revision_id, "Chatbot revision identifier"),
            (self.model_name, "Embedding model name"),
        ):
            _require_nonblank(value, description)
        if self.status is EmbeddingGenerationStatus.COMPLETED and self.failures:
            raise ValueError("Completed embedding generation cannot have failures.")
        if self.status is EmbeddingGenerationStatus.PARTIAL and (
            not self.representations or not self.failures
        ):
            raise ValueError("Partial generation requires outputs and failures.")
        if self.status is EmbeddingGenerationStatus.FAILED and (
            self.representations or not self.failures
        ):
            raise ValueError("Failed generation requires failures and no outputs.")


@dataclass(frozen=True, slots=True)
class EmbeddingExamination:
    """Inspectable vector values, statistics, and provenance."""

    representation_id: str
    vector: tuple[float, ...]
    dimensionality: int
    minimum: float
    maximum: float
    mean: float
    l2_norm: float
    normalized: bool
    provider_normalization_behavior: EmbeddingNormalizationBehavior
    pre_normalization_l2_norm: float | None
    model_name: str
    source_text: str
    instance_id: str
    revision_id: str
    source_id: str | None
    document_id: str | None
    chunk_id: str | None


@dataclass(frozen=True, slots=True)
class RetrievalConfiguration:
    """Metric-neutral semantic, lexical, and fusion configuration."""

    method: RetrievalMethod = RetrievalMethod.HYBRID
    semantic_metric: SemanticComparisonMetric = (
        SemanticComparisonMetric.COSINE
    )
    top_k: int = 5
    candidate_pool_size: int = 20
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    rrf_k: int = 60

    def __post_init__(self) -> None:
        if self.top_k < 1:
            raise ValueError("Retrieval top-K must be positive.")
        if self.candidate_pool_size < self.top_k:
            raise ValueError("Candidate pool size cannot be smaller than top-K.")
        if self.bm25_k1 <= 0:
            raise ValueError("BM25 k1 must be positive.")
        if not 0 <= self.bm25_b <= 1:
            raise ValueError("BM25 b must be between zero and one.")
        if self.rrf_k < 1:
            raise ValueError("RRF k must be positive.")


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    """Question and revision-scoped candidates for retrieval."""

    instance_id: str
    revision_id: str
    question: str
    chunks: tuple[ChatbotDocumentChunk, ...]
    representations: tuple[EmbeddingRepresentation, ...] = ()
    configuration: RetrievalConfiguration = field(
        default_factory=RetrievalConfiguration
    )
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.question, "Retrieval question")
        _require_nonblank(self.request_id, "Request identifier")


@dataclass(frozen=True, slots=True)
class RetrievalFailure:
    """Structured request- or candidate-level retrieval failure."""

    error: ChatbotError
    chunk_id: str | None = None
    representation_id: str | None = None


@dataclass(frozen=True, slots=True)
class RetrievalMatch:
    """Ranked chunk with method scores and complete source provenance."""

    rank: int
    chunk: ChatbotDocumentChunk
    representation_id: str | None
    representation_l2_norm: float | None
    semantic_score: float | None
    lexical_score: float | None
    semantic_rank: int | None
    lexical_rank: int | None
    combined_score: float


@dataclass(frozen=True, slots=True)
class RetrievalDiagnostics:
    """Candidate counts, component rankings, and available timing."""

    requested_method: RetrievalMethod
    semantic_metric: SemanticComparisonMetric
    chunk_count: int
    representation_count: int
    valid_semantic_candidate_count: int
    semantic_candidate_count: int
    lexical_candidate_count: int
    fused_candidate_count: int
    semantic_ranking: tuple[str, ...] = ()
    lexical_ranking: tuple[str, ...] = ()
    combined_ranking: tuple[str, ...] = ()
    query_embedding_duration_seconds: float | None = None
    retrieval_duration_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    """Retrieval matches, diagnostics, and explicit failures."""

    request_id: str
    instance_id: str
    revision_id: str
    status: RetrievalStatus
    matches: tuple[RetrievalMatch, ...]
    diagnostics: RetrievalDiagnostics
    failures: tuple[RetrievalFailure, ...] = ()
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class InferenceModelConfiguration:
    """Independent provider and generation settings for one LLM operation."""

    model_name: str
    context_window_tokens: int = 8192
    reserved_response_tokens: int = 1024
    temperature: float = 0.0
    timeout_seconds: float = 120.0
    provider_settings: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_nonblank(self.model_name, "Inference model name")
        if self.context_window_tokens < 1:
            raise ValueError("Inference context window must be positive.")
        if self.reserved_response_tokens < 1:
            raise ValueError("Reserved response tokens must be positive.")
        if self.reserved_response_tokens >= self.context_window_tokens:
            raise ValueError(
                "Reserved response tokens must be smaller than context window."
            )
        if self.temperature < 0:
            raise ValueError("Inference temperature cannot be negative.")
        if self.timeout_seconds <= 0:
            raise ValueError("Inference timeout must be positive.")
        object.__setattr__(
            self,
            "provider_settings",
            MappingProxyType(dict(self.provider_settings)),
        )


def _default_generation_configuration() -> InferenceModelConfiguration:
    return InferenceModelConfiguration(model_name="qwen2.5:7b")


def _default_assessment_configuration() -> InferenceModelConfiguration:
    return InferenceModelConfiguration(model_name="gemma3:4b")


@dataclass(frozen=True, slots=True)
class InferenceConfiguration:
    """Retrieval and independently configured sequential LLM operations."""

    retrieval: RetrievalConfiguration = field(
        default_factory=RetrievalConfiguration
    )
    generation: InferenceModelConfiguration = field(
        default_factory=_default_generation_configuration
    )
    assessment: InferenceModelConfiguration = field(
        default_factory=_default_assessment_configuration
    )
    evaluation_mode: bool = False

    def __post_init__(self) -> None:
        if self.generation.model_name == self.assessment.model_name:
            raise ValueError(
                "Answer generation and support assessment require distinct "
                "LLM model identities."
            )


@dataclass(frozen=True, slots=True)
class InferenceRequest:
    """A question and immutable revision-scoped inference inputs."""

    instance_id: str
    revision_id: str
    question: str
    chunks: tuple[ChatbotDocumentChunk, ...]
    representations: tuple[EmbeddingRepresentation, ...]
    source_locations: Mapping[str, str] = field(default_factory=dict)
    conversation_context: tuple[str, ...] = ()
    configuration: InferenceConfiguration = field(
        default_factory=InferenceConfiguration
    )
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        _require_nonblank(self.instance_id, "Chatbot instance identifier")
        _require_nonblank(self.revision_id, "Chatbot revision identifier")
        _require_nonblank(self.question, "Inference question")
        _require_nonblank(self.request_id, "Request identifier")
        for message in self.conversation_context:
            _require_nonblank(message, "Conversation message")
        object.__setattr__(
            self,
            "source_locations",
            MappingProxyType(dict(self.source_locations)),
        )


@dataclass(frozen=True, slots=True)
class InferenceEvidence:
    """Retrieved authoritative text supplied to answer generation."""

    evidence_id: str
    match: RetrievalMatch
    source_location: str | None
    supplied_to_model: bool
    exclusion_reason: str | None = None


@dataclass(frozen=True, slots=True)
class AnswerSourceReference:
    """Validated generated-answer reference to supplied evidence."""

    evidence_id: str
    source_id: str
    document_id: str
    chunk_id: str
    source_location: str | None


@dataclass(frozen=True, slots=True)
class GeneratedClaim:
    """One factual claim returned by answer generation."""

    claim_id: str
    text: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GeneratedAnswer:
    """Original structured answer retained before support disposition."""

    text: str
    claims: tuple[GeneratedClaim, ...]
    source_references: tuple[AnswerSourceReference, ...]
    reported_insufficient_evidence: bool
    reported_conflicting_evidence: bool


@dataclass(frozen=True, slots=True)
class ClaimSupportAssessment:
    """Semantic support determination for one generated factual claim."""

    claim_id: str
    claim_text: str
    classification: AnswerSupportClassification
    evidence_ids: tuple[str, ...]
    rationale: str


@dataclass(frozen=True, slots=True)
class AnswerSupportAssessment:
    """Claim-level and overall evidence-support assessment."""

    overall_classification: AnswerSupportClassification
    claims: tuple[ClaimSupportAssessment, ...]
    summary: str


@dataclass(frozen=True, slots=True)
class InferenceFailure:
    """Structured failure from one inference stage."""

    stage: str
    error: ChatbotError


@dataclass(frozen=True, slots=True)
class InferenceDiagnostics:
    """Retrieval, context, model, validation, and timing diagnostics."""

    generation_model_name: str
    assessment_model_name: str
    generation_provider_name: str | None
    assessment_provider_name: str | None
    generation_provider_settings: Mapping[str, object]
    assessment_provider_settings: Mapping[str, object]
    generation_timeout_seconds: float
    assessment_timeout_seconds: float
    generation_temperature: float
    assessment_temperature: float
    retrieval_configuration: RetrievalConfiguration
    retrieved_evidence_ids: tuple[str, ...]
    supplied_evidence_ids: tuple[str, ...]
    excluded_evidence_ids: tuple[str, ...]
    estimated_instruction_tokens: int
    estimated_question_tokens: int
    estimated_conversation_tokens: int
    estimated_evidence_tokens: int
    generation_reserved_response_tokens: int
    generation_context_window_tokens: int
    generation_available_context_tokens: int
    assessment_reserved_response_tokens: int
    assessment_context_window_tokens: int
    assessment_available_context_tokens: int
    generation_input_tokens: int | None
    generation_output_tokens: int | None
    generation_duration_seconds: float | None
    assessment_input_tokens: int | None
    assessment_output_tokens: int | None
    assessment_duration_seconds: float | None
    validation_messages: tuple[str, ...]
    final_disposition: InferenceDisposition


@dataclass(frozen=True, slots=True)
class InferenceResult:
    """Validated source-grounded response and retained diagnostic artifacts."""

    request_id: str
    instance_id: str
    revision_id: str
    status: InferenceStatus
    final_answer: str
    evidence: tuple[InferenceEvidence, ...]
    generated_answer: GeneratedAnswer | None
    support_assessment: AnswerSupportAssessment | None
    diagnostics: InferenceDiagnostics
    failures: tuple[InferenceFailure, ...] = ()
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))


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
