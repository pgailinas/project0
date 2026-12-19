"""Environment-configured Chatbot Agent Dashboard service factory."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

from project0.agents.chatbot.chatbot_agent_ui_service import ChatbotAgentUIService
from project0.agents.chatbot.chatbot_instance_service import ChatbotInstanceService
from project0.agents.chatbot.chatbot_filesystem_service import ChatbotFilesystemService
from project0.agents.chatbot.document_processing_service import ChatbotDocumentProcessingService
from project0.agents.chatbot.embedding_providers import (
    DeterministicStubEmbeddingProvider,
    OllamaEmbeddingProvider,
)
from project0.agents.chatbot.embedding_service import ChatbotEmbeddingService
from project0.agents.chatbot.inference_providers import DeterministicChatbotReasoningProvider
from project0.agents.chatbot.inference_service import ChatbotInferenceService
from project0.agents.chatbot.retrieval_service import ChatbotRetrievalService
from project0.agents.chatbot.source_acquisition_service import ChatbotSourceAcquisitionService
from project0.models.chatbot_models import EmbeddingConfiguration
from project0.reasoning.providers.ollama_provider import OllamaReasoningProvider


def create_chatbot_agent_ui_service() -> ChatbotAgentUIService:
    """Build process-local Chatbot services from explicit environment settings."""

    mode = os.getenv("PROJECT0_CHATBOT_PROVIDER", "stub").strip().casefold()
    embedding_model = os.getenv(
        "PROJECT0_CHATBOT_EMBEDDING_MODEL", "nomic-embed-text"
    ).strip()
    generation_model = os.getenv(
        "PROJECT0_CHATBOT_GENERATION_MODEL", "qwen2.5:7b"
    ).strip()
    assessment_model = os.getenv(
        "PROJECT0_CHATBOT_ASSESSMENT_MODEL", "gemma3:4b"
    ).strip()
    if generation_model == assessment_model:
        raise ValueError("Chatbot generation and assessment models must differ.")
    base_url = os.getenv(
        "PROJECT0_CHATBOT_OLLAMA_BASE_URL", "http://127.0.0.1:11434"
    ).strip()
    timeout = float(os.getenv("PROJECT0_CHATBOT_OLLAMA_TIMEOUT_SECONDS", "120"))
    generation_base_url = os.getenv(
        "PROJECT0_CHATBOT_GENERATION_OLLAMA_BASE_URL", base_url
    ).strip()
    assessment_base_url = os.getenv(
        "PROJECT0_CHATBOT_ASSESSMENT_OLLAMA_BASE_URL", base_url
    ).strip()
    generation_timeout = float(
        os.getenv("PROJECT0_CHATBOT_GENERATION_TIMEOUT_SECONDS", str(timeout))
    )
    assessment_timeout = float(
        os.getenv("PROJECT0_CHATBOT_ASSESSMENT_TIMEOUT_SECONDS", str(timeout))
    )
    batch_size = int(os.getenv("PROJECT0_CHATBOT_EMBEDDING_BATCH_SIZE", "32"))
    maximum_redirects = int(os.getenv("PROJECT0_CHATBOT_MAXIMUM_REDIRECTS", "5"))
    maximum_sources = int(os.getenv("PROJECT0_CHATBOT_MAXIMUM_SOURCES", "20"))
    maximum_discovered_sources = int(
        os.getenv("PROJECT0_CHATBOT_MAXIMUM_DISCOVERED_SOURCES", "100")
    )
    maximum_discovery_depth = int(
        os.getenv("PROJECT0_CHATBOT_MAXIMUM_DISCOVERY_DEPTH", "2")
    )
    configured_filesystem_roots = os.getenv(
        "PROJECT0_CHATBOT_FILESYSTEM_ROOTS", ""
    )
    if configured_filesystem_roots.strip():
        filesystem_roots = tuple(
            value for value in configured_filesystem_roots.split(os.pathsep)
            if value.strip()
        )
    else:
        temporary_instance_root = (
            Path(tempfile.gettempdir()) / "project0-chatbot-instances"
        )
        temporary_instance_root.mkdir(parents=True, exist_ok=True)
        filesystem_roots = (str(temporary_instance_root),)
    instances = ChatbotInstanceService()
    embedding_configuration = EmbeddingConfiguration(
        model_name=(
            "deterministic-stub" if mode == "stub" else embedding_model
        ),
        endpoint_url=f"{base_url.rstrip('/')}/api/embed",
        timeout_seconds=timeout,
        batch_size=batch_size,
    )
    if mode == "stub":
        embedding_provider = DeterministicStubEmbeddingProvider(
            embedding_configuration, dimensionality=16
        )
        generation_provider = DeterministicChatbotReasoningProvider(
            generation_model,
            {
                "answer": "The available authoritative evidence supports this response [E1].",
                "claims": [{"claim_id": "C1", "text": "The response is grounded in the supplied authoritative evidence.", "evidence_ids": ["E1"]}],
                "insufficient_evidence": False,
                "conflicting_evidence": False,
            },
            duration_seconds=0.0,
        )
        assessment_provider = DeterministicChatbotReasoningProvider(
            assessment_model,
            {
                "overall_classification": "supported",
                "claims": [{"claim_id": "C1", "classification": "supported", "evidence_ids": ["E1"], "rationale": "E1 is the cited authoritative evidence."}],
                "summary": "Deterministic support assessment completed.",
            },
            duration_seconds=0.0,
        )
    elif mode == "ollama":
        embedding_provider = OllamaEmbeddingProvider(embedding_configuration)
        generation_provider = OllamaReasoningProvider(
            base_url=generation_base_url, timeout_seconds=generation_timeout
        )
        assessment_provider = OllamaReasoningProvider(
            base_url=assessment_base_url, timeout_seconds=assessment_timeout
        )
    else:
        raise ValueError("PROJECT0_CHATBOT_PROVIDER must be stub or ollama.")
    acquisition = ChatbotSourceAcquisitionService(
        instances,
        timeout_seconds=float(
            os.getenv("PROJECT0_CHATBOT_SOURCE_TIMEOUT_SECONDS", "30")
        ),
        maximum_redirects=maximum_redirects,
        maximum_discovered_sources=maximum_discovered_sources,
        maximum_discovery_depth=maximum_discovery_depth,
    )
    processing = ChatbotDocumentProcessingService(instances)
    embeddings = ChatbotEmbeddingService(
        instances, embedding_provider, embedding_configuration
    )
    retrieval = ChatbotRetrievalService(instances, embeddings)
    inference = ChatbotInferenceService(
        instances, retrieval, generation_provider, assessment_provider
    )
    return ChatbotAgentUIService(
        instances,
        acquisition,
        processing,
        embeddings,
        inference,
        mode,
        embedding_model if mode == "ollama" else "deterministic-stub",
        generation_model,
        assessment_model,
        maximum_sources,
        maximum_redirects,
        maximum_discovered_sources,
        maximum_discovery_depth,
        filesystem_service=ChatbotFilesystemService(filesystem_roots),
    )
