"""Verify retrieval and sequential source-grounded inference integration."""

from project0.agents.chatbot.chatbot_instance_service import ChatbotInstanceService
from project0.agents.chatbot.inference_providers import DeterministicChatbotReasoningProvider
from project0.agents.chatbot.inference_service import ChatbotInferenceService
from project0.agents.chatbot.retrieval_service import ChatbotRetrievalService
from project0.models.chatbot_models import (
    ChatbotDocumentChunk,
    ChatbotLifecycleStatus,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    InferenceConfiguration,
    InferenceRequest,
    InferenceStatus,
    RetrievalConfiguration,
    RetrievalMethod,
)


class _UnusedEmbeddingService:
    def generate_query(self, request: object) -> object:
        raise AssertionError("Lexical retrieval must not generate an embedding.")


def test_lexical_retrieval_flows_through_distinct_inference_models() -> None:
    """Retrieve evidence, generate an answer, then assess support."""

    instances = ChatbotInstanceService()
    instance = instances.create_instance(CreateChatbotInstanceRequest(name="Test"))
    revision = instances.create_revision(
        CreateChatbotRevisionRequest(instance_id=instance.instance_id)
    )
    instances.transition_revision(
        instance.instance_id, revision.revision_id, ChatbotLifecycleStatus.RUNNING
    )
    instances.transition_revision(
        instance.instance_id, revision.revision_id, ChatbotLifecycleStatus.COMPLETED
    )
    text = "Project0 uses authoritative retrieved evidence."
    chunk = ChatbotDocumentChunk(
        chunk_id="chunk-1",
        document_id="document-1",
        instance_id=instance.instance_id,
        revision_id=revision.revision_id,
        source_id="source-1",
        chunk_index=0,
        text=text,
        start_offset=0,
        end_offset=len(text),
    )
    generation = DeterministicChatbotReasoningProvider(
        "qwen2.5:7b",
        {
            "answer": "Project0 uses authoritative evidence [E1].",
            "claims": [{"claim_id": "C1", "text": "Project0 uses authoritative evidence.", "evidence_ids": ["E1"]}],
            "insufficient_evidence": False,
            "conflicting_evidence": False,
        },
    )
    assessment = DeterministicChatbotReasoningProvider(
        "gemma3:4b",
        {
            "overall_classification": "supported",
            "claims": [{"claim_id": "C1", "classification": "supported", "evidence_ids": ["E1"], "rationale": "E1 supports the claim."}],
            "summary": "Supported.",
        },
    )
    retrieval = ChatbotRetrievalService(
        instances, _UnusedEmbeddingService()  # type: ignore[arg-type]
    )
    service = ChatbotInferenceService(instances, retrieval, generation, assessment)

    result = service.infer(
        InferenceRequest(
            instance_id=instance.instance_id,
            revision_id=revision.revision_id,
            question="What evidence does Project0 use?",
            chunks=(chunk,),
            representations=(),
            source_locations={"source-1": "/sources/project0.md"},
            configuration=InferenceConfiguration(
                retrieval=RetrievalConfiguration(method=RetrievalMethod.LEXICAL),
                evaluation_mode=True,
            ),
        )
    )

    assert result.status is InferenceStatus.COMPLETED
    assert result.evidence[0].match.chunk == chunk
    assert result.generated_answer is not None
    assert result.support_assessment is not None
    assert generation.requests[0].model_name == "qwen2.5:7b"
    assert assessment.requests[0].model_name == "gemma3:4b"
