"""Deterministic provider support for Chatbot inference tests."""

from __future__ import annotations

from dataclasses import dataclass, field
import json

from project0.models.reasoning_models import ProviderRequest, ProviderResponse


@dataclass(slots=True)
class DeterministicChatbotReasoningProvider:
    """Return one operation-specific structured response deterministically."""

    model_name: str
    structured_output: dict[str, object]
    provider_name: str = "chatbot-deterministic-stub"
    input_tokens: int | None = None
    output_tokens: int | None = None
    duration_seconds: float | None = None
    error: Exception | None = None
    requests: list[ProviderRequest] = field(default_factory=list, init=False)

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Record the request and return the independently configured output."""

        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return ProviderResponse(
            provider_name=self.provider_name,
            model_name=self.model_name,
            content=json.dumps(self.structured_output, sort_keys=True),
            structured_output=dict(self.structured_output),
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            duration_seconds=self.duration_seconds,
        )
