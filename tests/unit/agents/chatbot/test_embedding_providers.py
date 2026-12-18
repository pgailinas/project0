"""Verify live and deterministic Chatbot embedding providers."""

import math

import httpx
import pytest

from project0.agents.chatbot.embedding_providers import (
    DeterministicStubEmbeddingProvider,
    EmbeddingProviderError,
    OllamaEmbeddingProvider,
)
from project0.models.chatbot_models import (
    EmbeddingConfiguration,
    EmbeddingInputType,
    EmbeddingNormalizationBehavior,
    EmbeddingProviderFailureCode,
    EmbeddingProviderRequest,
)


def _request(input_type: EmbeddingInputType) -> EmbeddingProviderRequest:
    return EmbeddingProviderRequest(
        inputs=("one", "two"),
        input_type=input_type,
        model_name="nomic-embed-text",
    )


def test_ollama_uses_prefixes_and_disables_truncation() -> None:
    """Send model-specific document prefixes with truncate explicitly false."""

    captured: dict[str, object] = {}

    def post(url: str, **kwargs: object) -> httpx.Response:
        captured.update(url=url, **kwargs)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "model": "nomic-embed-text",
                "embeddings": [[1.0, 0.0], [0.0, 1.0]],
                "total_duration": 2_000_000_000,
                "prompt_eval_count": 7,
            },
        )

    response = OllamaEmbeddingProvider(http_post=post).embed(
        _request(EmbeddingInputType.DOCUMENT)
    )

    assert captured["json"] == {
        "model": "nomic-embed-text",
        "input": ["search_document: one", "search_document: two"],
        "truncate": False,
    }
    assert captured["timeout"] == 120.0
    assert response.duration_seconds == 2.0
    assert response.input_token_count == 7
    assert (
        response.normalization_behavior
        is EmbeddingNormalizationBehavior.UNKNOWN
    )
    assert response.pre_normalization_l2_norms == (None, None)


def test_ollama_uses_query_prefix() -> None:
    """Distinguish query representations from document representations."""

    captured: dict[str, object] = {}

    def post(url: str, **kwargs: object) -> httpx.Response:
        captured.update(**kwargs)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"embeddings": [[1.0], [1.0]]},
        )

    OllamaEmbeddingProvider(http_post=post).embed(
        _request(EmbeddingInputType.QUERY)
    )

    assert captured["json"]["input"] == [  # type: ignore[index]
        "search_query: one",
        "search_query: two",
    ]


def test_ollama_reports_context_limit_without_truncating() -> None:
    """Expose an over-context response as a structured provider failure."""

    def post(url: str, **kwargs: object) -> httpx.Response:
        del kwargs
        return httpx.Response(
            400,
            request=httpx.Request("POST", url),
            text="input exceeds the context length",
        )

    with pytest.raises(EmbeddingProviderError) as raised:
        OllamaEmbeddingProvider(http_post=post).embed(
            _request(EmbeddingInputType.DOCUMENT)
        )

    assert raised.value.code is EmbeddingProviderFailureCode.CONTEXT_LIMIT


def test_stub_is_deterministic_normalized_and_purpose_sensitive() -> None:
    """Create stable normalized vectors that vary by semantic purpose."""

    config = EmbeddingConfiguration(model_name="deterministic-stub")
    provider = DeterministicStubEmbeddingProvider(config, dimensionality=5)
    document_request = EmbeddingProviderRequest(
        inputs=("same text",),
        input_type=EmbeddingInputType.DOCUMENT,
        model_name=config.model_name,
    )
    query_request = EmbeddingProviderRequest(
        inputs=("same text",),
        input_type=EmbeddingInputType.QUERY,
        model_name=config.model_name,
    )

    first_response = provider.embed(document_request)
    first = first_response.vectors[0]
    second = provider.embed(document_request).vectors[0]
    query = provider.embed(query_request).vectors[0]

    assert first == second
    assert first != query
    assert len(first) == 5
    assert math.sqrt(sum(value * value for value in first)) == pytest.approx(1.0)
    assert (
        first_response.normalization_behavior
        is EmbeddingNormalizationBehavior.RETURNS_NORMALIZED
    )
    assert first_response.pre_normalization_l2_norms[0] is not None
