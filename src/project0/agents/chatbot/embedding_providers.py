"""Live Ollama and deterministic Chatbot embedding providers."""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256
import math
import random
from typing import Any

import httpx

from project0.models.chatbot_models import (
    EmbeddingConfiguration,
    EmbeddingInputType,
    EmbeddingNormalizationBehavior,
    EmbeddingProviderFailureCode,
    EmbeddingProviderRequest,
    EmbeddingProviderResponse,
)


class EmbeddingProviderError(RuntimeError):
    """Structured provider failure safe for service-level reporting."""

    def __init__(
        self,
        code: EmbeddingProviderFailureCode,
        message: str,
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


def _prefixed_inputs(request: EmbeddingProviderRequest) -> list[str]:
    prefix = (
        "search_document:"
        if request.input_type is EmbeddingInputType.DOCUMENT
        else "search_query:"
    )
    return [f"{prefix} {value}" for value in request.inputs]


class OllamaEmbeddingProvider:
    """Generate embeddings through Ollama's non-truncating embed API."""

    def __init__(
        self,
        configuration: EmbeddingConfiguration | None = None,
        http_post: Callable[..., httpx.Response] = httpx.post,
    ) -> None:
        self.configuration = configuration or EmbeddingConfiguration()
        self._http_post = http_post

    def embed(
        self, request: EmbeddingProviderRequest
    ) -> EmbeddingProviderResponse:
        """Submit purpose-prefixed inputs with silent truncation disabled."""

        if request.model_name != self.configuration.model_name:
            raise EmbeddingProviderError(
                EmbeddingProviderFailureCode.REQUEST_FAILED,
                "Provider request model does not match its configuration.",
            )
        try:
            response = self._http_post(
                self.configuration.endpoint_url,
                json={
                    "model": request.model_name,
                    "input": _prefixed_inputs(request),
                    "truncate": False,
                },
                timeout=self.configuration.timeout_seconds,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            detail = error.response.text
            lowered = detail.casefold()
            if any(
                marker in lowered
                for marker in ("context length", "context window", "too long")
            ):
                raise EmbeddingProviderError(
                    EmbeddingProviderFailureCode.CONTEXT_LIMIT,
                    "Embedding input exceeded the model context limit; "
                    "it was not truncated.",
                ) from error
            raise EmbeddingProviderError(
                EmbeddingProviderFailureCode.REQUEST_FAILED,
                "Ollama embedding request failed with HTTP "
                f"{error.response.status_code}.",
                retryable=error.response.status_code >= 500,
            ) from error
        except httpx.HTTPError as error:
            raise EmbeddingProviderError(
                EmbeddingProviderFailureCode.REQUEST_FAILED,
                f"Ollama embedding request failed: {error}",
                retryable=True,
            ) from error

        try:
            payload: Any = response.json()
            raw_vectors = payload["embeddings"]
            if not isinstance(raw_vectors, list):
                raise TypeError("embeddings must be a list")
            vectors_list: list[tuple[float, ...]] = []
            for vector in raw_vectors:
                if not isinstance(vector, list) or any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    for value in vector
                ):
                    raise TypeError("embedding values must be numeric")
                vectors_list.append(tuple(float(value) for value in vector))
            vectors = tuple(vectors_list)
            if len(vectors) != len(request.inputs):
                raise ValueError("provider returned the wrong vector count")
            duration = payload.get("total_duration")
            token_count = payload.get("prompt_eval_count")
            return EmbeddingProviderResponse(
                model_name=str(payload.get("model") or request.model_name),
                vectors=vectors,
                normalization_behavior=(
                    self.configuration.provider_normalization_behavior
                ),
                duration_seconds=(
                    float(duration) / 1_000_000_000
                    if duration is not None
                    else None
                ),
                input_token_count=(
                    int(token_count) if token_count is not None else None
                ),
                metadata={
                    key: value
                    for key, value in payload.items()
                    if key not in {"embeddings", "model"}
                },
            )
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise EmbeddingProviderError(
                EmbeddingProviderFailureCode.INVALID_RESPONSE,
                f"Ollama returned an invalid embedding response: {error}",
            ) from error


class DeterministicStubEmbeddingProvider:
    """Produce stable normalized vectors without external execution."""

    def __init__(
        self,
        configuration: EmbeddingConfiguration | None = None,
        dimensionality: int = 8,
    ) -> None:
        self.configuration = configuration or EmbeddingConfiguration(
            model_name="deterministic-stub"
        )
        if dimensionality < 1:
            raise ValueError("Stub embedding dimensionality must be positive.")
        self.dimensionality = dimensionality

    def embed(
        self, request: EmbeddingProviderRequest
    ) -> EmbeddingProviderResponse:
        """Generate deterministic, model- and purpose-sensitive vectors."""

        if request.model_name != self.configuration.model_name:
            raise EmbeddingProviderError(
                EmbeddingProviderFailureCode.REQUEST_FAILED,
                "Provider request model does not match its configuration.",
            )
        generated = tuple(
            self._vector_with_original_norm(text)
            for text in _prefixed_inputs(request)
        )
        return EmbeddingProviderResponse(
            model_name=request.model_name,
            vectors=tuple(vector for vector, _ in generated),
            normalization_behavior=(
                EmbeddingNormalizationBehavior.RETURNS_NORMALIZED
            ),
            pre_normalization_l2_norms=tuple(
                norm for _, norm in generated
            ),
        )

    def _vector_with_original_norm(
        self, text: str
    ) -> tuple[tuple[float, ...], float]:
        seed = int.from_bytes(
            sha256(
                f"{self.configuration.model_name}\0{text}".encode("utf-8")
            ).digest(),
            "big",
        )
        generator = random.Random(seed)
        values = [
            generator.uniform(-1.0, 1.0)
            for _ in range(self.dimensionality)
        ]
        norm = math.sqrt(sum(value * value for value in values))
        return tuple(value / norm for value in values), norm
