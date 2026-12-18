"""Deterministic semantic, lexical, and hybrid Chatbot retrieval."""

from __future__ import annotations

from collections import Counter
import math
from time import perf_counter
import re

from project0.interfaces.chatbot_interfaces import (
    ChatbotEmbeddingServiceProtocol,
    ChatbotInstanceServiceProtocol,
)
from project0.models.chatbot_models import (
    ChatbotDocumentChunk,
    ChatbotError,
    ChatbotErrorCode,
    EmbeddingInputType,
    EmbeddingRepresentation,
    QueryEmbeddingRequest,
    RetrievalDiagnostics,
    RetrievalFailure,
    RetrievalMatch,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalResult,
    RetrievalStatus,
    SemanticComparisonMetric,
)


_TOKEN_PATTERN = re.compile(
    r"[A-Za-z0-9]+(?:(?:\:\:|[._/#@+\-_])[A-Za-z0-9]+)*(?:\+\+|#)?",
    re.UNICODE,
)


class ChatbotRetrievalService:
    """Rank revision-scoped chunks without mutating their representations."""

    def __init__(
        self,
        instance_service: ChatbotInstanceServiceProtocol,
        embedding_service: ChatbotEmbeddingServiceProtocol,
    ) -> None:
        self._instance_service = instance_service
        self._embedding_service = embedding_service

    def retrieve(self, request: RetrievalRequest) -> RetrievalResult:
        """Execute exactly the configured retrieval method."""

        started = perf_counter()
        self._instance_service.get_revision(
            request.instance_id, request.revision_id
        )
        failures: list[RetrievalFailure] = []
        chunks = self._valid_chunks(request, failures)
        if not chunks:
            if not failures:
                failures.append(
                    self._failure(
                        request,
                        ChatbotErrorCode.EMPTY_RETRIEVAL_COLLECTION,
                        "Retrieval requires at least one document chunk.",
                    )
                )
            return self._result(
                request,
                RetrievalStatus.FAILED,
                (),
                failures,
                started,
            )

        semantic: list[tuple[str, float, EmbeddingRepresentation]] = []
        lexical: list[tuple[str, float]] = []
        query_duration: float | None = None
        method = request.configuration.method

        if method in (RetrievalMethod.SEMANTIC, RetrievalMethod.HYBRID):
            semantic, query_duration, semantic_failures = self._semantic(
                request, chunks
            )
            failures.extend(semantic_failures)
            if not semantic:
                if not semantic_failures:
                    failures.append(
                        self._failure(
                            request,
                            ChatbotErrorCode.NO_RETRIEVAL_RESULTS,
                            "Semantic retrieval produced no candidates.",
                        )
                    )
                return self._result(
                    request,
                    RetrievalStatus.FAILED,
                    (),
                    failures,
                    started,
                    query_duration=query_duration,
                    chunk_count=len(chunks),
                )

        if method in (RetrievalMethod.LEXICAL, RetrievalMethod.HYBRID):
            lexical = self._bm25(request.question, chunks, request)
            if not lexical:
                failures.append(
                    self._failure(
                        request,
                        ChatbotErrorCode.NO_RETRIEVAL_RESULTS,
                        "Lexical retrieval found no matching terms.",
                    )
                )
                return self._result(
                    request,
                    (
                        RetrievalStatus.NO_RESULTS
                        if method is RetrievalMethod.LEXICAL
                        else RetrievalStatus.FAILED
                    ),
                    (),
                    failures,
                    started,
                    query_duration=query_duration,
                    chunk_count=len(chunks),
                    semantic=semantic,
                )

        matches = self._rank(request, chunks, semantic, lexical)
        if not matches:
            failures.append(
                self._failure(
                    request,
                    ChatbotErrorCode.NO_RETRIEVAL_RESULTS,
                    "Retrieval produced no ranked results.",
                )
            )
            status = RetrievalStatus.NO_RESULTS
        elif failures:
            status = RetrievalStatus.PARTIAL
        else:
            status = RetrievalStatus.COMPLETED
        return self._result(
            request,
            status,
            matches,
            failures,
            started,
            query_duration=query_duration,
            chunk_count=len(chunks),
            semantic=semantic,
            lexical=lexical,
        )

    def _valid_chunks(
        self,
        request: RetrievalRequest,
        failures: list[RetrievalFailure],
    ) -> dict[str, ChatbotDocumentChunk]:
        chunks: dict[str, ChatbotDocumentChunk] = {}
        for chunk in request.chunks:
            if (chunk.instance_id, chunk.revision_id) != (
                request.instance_id,
                request.revision_id,
            ):
                failures.append(
                    self._failure(
                        request,
                        ChatbotErrorCode.IDENTITY_MISMATCH,
                        "Document chunk does not belong to the retrieval scope.",
                        chunk_id=chunk.chunk_id,
                    )
                )
            elif chunk.chunk_id in chunks:
                failures.append(
                    self._failure(
                        request,
                        ChatbotErrorCode.INVALID_REQUEST,
                        "Document chunk identifiers must be unique.",
                        chunk_id=chunk.chunk_id,
                    )
                )
            else:
                chunks[chunk.chunk_id] = chunk
        return chunks

    def _semantic(
        self,
        request: RetrievalRequest,
        chunks: dict[str, ChatbotDocumentChunk],
    ) -> tuple[
        list[tuple[str, float, EmbeddingRepresentation]],
        float | None,
        list[RetrievalFailure],
    ]:
        failures: list[RetrievalFailure] = []
        if not request.representations:
            failures.append(
                self._failure(
                    request,
                    ChatbotErrorCode.EMPTY_RETRIEVAL_COLLECTION,
                    "Semantic retrieval requires document representations.",
                )
            )
            return [], None, failures
        query_result = self._embedding_service.generate_query(
            QueryEmbeddingRequest(
                instance_id=request.instance_id,
                revision_id=request.revision_id,
                query=request.question,
            )
        )
        if not query_result.representations:
            failures.extend(
                RetrievalFailure(error=failure.error)
                for failure in query_result.failures
            )
            return [], query_result.duration_seconds, failures
        query = query_result.representations[0]
        query_error = self._query_representation_error(request, query)
        if query_error is not None:
            failures.append(
                self._failure(
                    request,
                    ChatbotErrorCode.INCOMPATIBLE_REPRESENTATION,
                    query_error,
                    representation_id=query.representation_id,
                )
            )
            return [], query_result.duration_seconds, failures
        ranked: list[tuple[str, float, EmbeddingRepresentation]] = []
        seen_chunks: set[str] = set()
        for representation in request.representations:
            reason = self._representation_error(
                request, representation, query, chunks, seen_chunks
            )
            if reason is not None:
                failures.append(
                    self._failure(
                        request,
                        ChatbotErrorCode.INCOMPATIBLE_REPRESENTATION,
                        reason,
                        chunk_id=representation.chunk_id,
                        representation_id=representation.representation_id,
                    )
                )
                continue
            chunk_id = representation.chunk_id
            assert chunk_id is not None
            seen_chunks.add(chunk_id)
            score = self._semantic_score(
                query,
                representation,
                request.configuration.semantic_metric,
            )
            ranked.append((chunk_id, score, representation))
        reverse = (
            request.configuration.semantic_metric
            is not SemanticComparisonMetric.EUCLIDEAN
        )
        ranked.sort(
            key=lambda item: (
                -item[1] if reverse else item[1],
                item[0],
                item[2].representation_id,
            )
        )
        return (
            ranked[: request.configuration.candidate_pool_size],
            query_result.duration_seconds,
            failures,
        )

    @staticmethod
    def _query_representation_error(
        request: RetrievalRequest,
        query: EmbeddingRepresentation,
    ) -> str | None:
        if query.input_type is not EmbeddingInputType.QUERY:
            return "Question embedding is not a query representation."
        if (query.instance_id, query.revision_id) != (
            request.instance_id,
            request.revision_id,
        ):
            return "Question embedding does not belong to the retrieval scope."
        if not query.vector or any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in query.vector
        ):
            return "Question embedding contains invalid numerical values."
        actual_norm = math.sqrt(sum(value * value for value in query.vector))
        if actual_norm == 0:
            return "Question embedding has zero magnitude."
        if not math.isclose(
            actual_norm, query.l2_norm, rel_tol=1e-9, abs_tol=1e-12
        ):
            return "Question embedding magnitude is inconsistent."
        return None

    @staticmethod
    def _representation_error(
        request: RetrievalRequest,
        representation: EmbeddingRepresentation,
        query: EmbeddingRepresentation,
        chunks: dict[str, ChatbotDocumentChunk],
        seen_chunks: set[str],
    ) -> str | None:
        if representation.input_type is not EmbeddingInputType.DOCUMENT:
            return "Retrieval candidate is not a document representation."
        if (representation.instance_id, representation.revision_id) != (
            request.instance_id,
            request.revision_id,
        ):
            return "Representation does not belong to the retrieval scope."
        if representation.model_name != query.model_name:
            return "Document and question embedding models are incompatible."
        if representation.dimensionality != query.dimensionality:
            return "Document and question vector dimensions are incompatible."
        if representation.chunk_id not in chunks:
            return "Representation does not identify an available document chunk."
        if representation.chunk_id in seen_chunks:
            return "Multiple representations identify the same document chunk."
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in representation.vector
        ):
            return "Representation contains an invalid numerical value."
        actual_norm = math.sqrt(
            sum(value * value for value in representation.vector)
        )
        if actual_norm == 0:
            return "Representation has zero magnitude."
        if not math.isclose(
            actual_norm, representation.l2_norm, rel_tol=1e-9, abs_tol=1e-12
        ):
            return "Stored representation magnitude is inconsistent."
        return None

    @staticmethod
    def _semantic_score(
        query: EmbeddingRepresentation,
        document: EmbeddingRepresentation,
        metric: SemanticComparisonMetric,
    ) -> float:
        dot = sum(
            query_value * document_value
            for query_value, document_value in zip(
                query.vector, document.vector
            )
        )
        if metric is SemanticComparisonMetric.DOT_PRODUCT:
            return dot
        if metric is SemanticComparisonMetric.EUCLIDEAN:
            return math.sqrt(
                sum(
                    (query_value - document_value) ** 2
                    for query_value, document_value in zip(
                        query.vector, document.vector
                    )
                )
            )
        return dot / (query.l2_norm * document.l2_norm)

    def _bm25(
        self,
        question: str,
        chunks: dict[str, ChatbotDocumentChunk],
        request: RetrievalRequest,
    ) -> list[tuple[str, float]]:
        query_terms = tuple(dict.fromkeys(self._tokens(question)))
        documents = {
            chunk_id: self._tokens(chunk.text)
            for chunk_id, chunk in chunks.items()
        }
        if not query_terms or not documents:
            return []
        average_length = sum(map(len, documents.values())) / len(documents)
        if average_length == 0:
            return []
        document_frequency = {
            term: sum(term in tokens for tokens in documents.values())
            for term in query_terms
        }
        scores: list[tuple[str, float]] = []
        for chunk_id, tokens in documents.items():
            frequencies = Counter(tokens)
            score = 0.0
            for term in query_terms:
                frequency = frequencies[term]
                if not frequency:
                    continue
                count = document_frequency[term]
                inverse_frequency = math.log(
                    1 + (len(documents) - count + 0.5) / (count + 0.5)
                )
                length_factor = 1 - request.configuration.bm25_b + (
                    request.configuration.bm25_b
                    * len(tokens)
                    / average_length
                )
                score += inverse_frequency * (
                    frequency * (request.configuration.bm25_k1 + 1)
                ) / (
                    frequency
                    + request.configuration.bm25_k1 * length_factor
                )
            if score > 0:
                scores.append((chunk_id, score))
        scores.sort(key=lambda item: (-item[1], item[0]))
        return scores[: request.configuration.candidate_pool_size]

    @staticmethod
    def _tokens(text: str) -> tuple[str, ...]:
        return tuple(
            match.group(0).casefold()
            for match in _TOKEN_PATTERN.finditer(text)
        )

    def _rank(
        self,
        request: RetrievalRequest,
        chunks: dict[str, ChatbotDocumentChunk],
        semantic: list[tuple[str, float, EmbeddingRepresentation]],
        lexical: list[tuple[str, float]],
    ) -> tuple[RetrievalMatch, ...]:
        semantic_values = {
            chunk_id: (score, rank, representation)
            for rank, (chunk_id, score, representation) in enumerate(
                semantic, start=1
            )
        }
        lexical_values = {
            chunk_id: (score, rank)
            for rank, (chunk_id, score) in enumerate(lexical, start=1)
        }
        method = request.configuration.method
        if method is RetrievalMethod.SEMANTIC:
            order = [chunk_id for chunk_id, _, _ in semantic]
            combined = {
                chunk_id: semantic_values[chunk_id][0] for chunk_id in order
            }
        elif method is RetrievalMethod.LEXICAL:
            order = [chunk_id for chunk_id, _ in lexical]
            combined = {
                chunk_id: lexical_values[chunk_id][0] for chunk_id in order
            }
        else:
            candidate_ids = set(semantic_values) | set(lexical_values)
            combined = {
                chunk_id: (
                    (1 / (request.configuration.rrf_k + semantic_values[chunk_id][1]))
                    if chunk_id in semantic_values
                    else 0
                )
                + (
                    (1 / (request.configuration.rrf_k + lexical_values[chunk_id][1]))
                    if chunk_id in lexical_values
                    else 0
                )
                for chunk_id in candidate_ids
            }
            order = sorted(candidate_ids, key=lambda value: (-combined[value], value))
        matches: list[RetrievalMatch] = []
        for rank, chunk_id in enumerate(order[: request.configuration.top_k], start=1):
            semantic_value = semantic_values.get(chunk_id)
            lexical_value = lexical_values.get(chunk_id)
            representation = semantic_value[2] if semantic_value else None
            matches.append(
                RetrievalMatch(
                    rank=rank,
                    chunk=chunks[chunk_id],
                    representation_id=(
                        representation.representation_id
                        if representation
                        else None
                    ),
                    representation_l2_norm=(
                        representation.l2_norm if representation else None
                    ),
                    semantic_score=(
                        semantic_value[0] if semantic_value else None
                    ),
                    lexical_score=(
                        lexical_value[0] if lexical_value else None
                    ),
                    semantic_rank=(
                        semantic_value[1] if semantic_value else None
                    ),
                    lexical_rank=(
                        lexical_value[1] if lexical_value else None
                    ),
                    combined_score=combined[chunk_id],
                )
            )
        return tuple(matches)

    def _result(
        self,
        request: RetrievalRequest,
        status: RetrievalStatus,
        matches: tuple[RetrievalMatch, ...],
        failures: list[RetrievalFailure],
        started: float,
        *,
        query_duration: float | None = None,
        chunk_count: int = 0,
        semantic: list[tuple[str, float, EmbeddingRepresentation]] | None = None,
        lexical: list[tuple[str, float]] | None = None,
    ) -> RetrievalResult:
        semantic = semantic or []
        lexical = lexical or []
        return RetrievalResult(
            request_id=request.request_id,
            instance_id=request.instance_id,
            revision_id=request.revision_id,
            status=status,
            matches=matches,
            failures=tuple(failures),
            diagnostics=RetrievalDiagnostics(
                requested_method=request.configuration.method,
                semantic_metric=request.configuration.semantic_metric,
                chunk_count=chunk_count,
                representation_count=len(request.representations),
                valid_semantic_candidate_count=len(semantic),
                semantic_candidate_count=(
                    len(request.representations)
                    if request.configuration.method
                    in (RetrievalMethod.SEMANTIC, RetrievalMethod.HYBRID)
                    else 0
                ),
                lexical_candidate_count=len(lexical),
                fused_candidate_count=(
                    len(
                        set(item[0] for item in semantic)
                        | set(item[0] for item in lexical)
                    )
                    if request.configuration.method is RetrievalMethod.HYBRID
                    else 0
                ),
                semantic_ranking=tuple(item[0] for item in semantic),
                lexical_ranking=tuple(item[0] for item in lexical),
                combined_ranking=tuple(match.chunk.chunk_id for match in matches),
                query_embedding_duration_seconds=query_duration,
                retrieval_duration_seconds=perf_counter() - started,
            ),
        )

    @staticmethod
    def _failure(
        request: RetrievalRequest,
        code: ChatbotErrorCode,
        message: str,
        *,
        chunk_id: str | None = None,
        representation_id: str | None = None,
    ) -> RetrievalFailure:
        return RetrievalFailure(
            error=ChatbotError(
                code=code,
                operation="retrieve",
                message=message,
                instance_id=request.instance_id,
                revision_id=request.revision_id,
            ),
            chunk_id=chunk_id,
            representation_id=representation_id,
        )
