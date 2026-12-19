"""Verify process-local Chatbot Dashboard workflow coordination."""

from pathlib import Path

import pytest

from project0.agents.chatbot.chatbot_dashboard_factory import create_chatbot_agent_ui_service
from project0.models.chatbot_models import (
    ChatbotSourceDefinition,
    ChatbotSourceType,
    InferenceModelConfiguration,
    RetrievalMethod,
    SemanticComparisonMetric,
)


def _service(monkeypatch: pytest.MonkeyPatch, root: Path):
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(root))
    return create_chatbot_agent_ui_service()


def test_prepares_authorizes_and_converses_with_isolated_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service(monkeypatch, tmp_path)
    source = tmp_path / "guide.md"
    source.write_text("# Guide\nProject0 uses authoritative evidence.", encoding="utf-8")
    instance_id, revision_id = service.create_instance(
        "Assistant", str(tmp_path)
    )

    preparation = service.prepare(
        instance_id,
        revision_id,
        (
            ChatbotSourceDefinition(
                ChatbotSourceType.FILE,
                str(source),
                str(tmp_path),
            ),
        ),
    )

    assert preparation.acquisition.snapshots
    assert preparation.processing.chunks
    assert preparation.embeddings.representations
    assert service.progress_for(revision_id)["stage"] == "complete"
    assert service.page()["examinations"]
    service.authorize_evaluation(instance_id, revision_id)
    result = service.ask(
        instance_id,
        revision_id,
        "What does Project0 use?",
        RetrievalMethod.LEXICAL,
        SemanticComparisonMetric.COSINE,
        1,
        1,
        InferenceModelConfiguration(model_name="qwen2.5:7b"),
        InferenceModelConfiguration(model_name="gemma3:4b"),
    )
    assert result.final_answer
    assert len(service.page()["conversation"]) == 1
    service.queue_inference(instance_id, revision_id, "Pending question")
    with pytest.raises(ValueError, match="already active"):
        service.queue_inference(instance_id, revision_id, "Duplicate question")
    service.ask(
        instance_id,
        revision_id,
        "Pending question",
        RetrievalMethod.LEXICAL,
        SemanticComparisonMetric.COSINE,
        1,
        1,
        InferenceModelConfiguration(model_name="qwen2.5:7b"),
        InferenceModelConfiguration(model_name="gemma3:4b"),
    )
    service.new_conversation(instance_id, revision_id)
    assert service.page()["conversation"] == ()
    assert len(service.state.archived_conversations[(instance_id, revision_id)]) == 1

    replacement_id = service.modify_sources(instance_id, revision_id)
    assert service.page()["selected_revision_id"] == replacement_id
    assert service.page()["conversation"] == ()
    assert service.state.source_definitions[replacement_id] == (
        service.state.source_definitions[revision_id]
    )
    assert revision_id in service.state.preparation_by_revision


def test_preparation_failure_is_structured_and_does_not_authorize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service(monkeypatch, tmp_path)
    instance_id, revision_id = service.create_instance(
        "Assistant", str(tmp_path)
    )
    outside = tmp_path.parent / "outside.md"

    with pytest.raises(ValueError, match="No source snapshots"):
        service.prepare(
            instance_id,
            revision_id,
            (
                ChatbotSourceDefinition(
                    ChatbotSourceType.FILE,
                    str(outside),
                    str(tmp_path),
                ),
            ),
        )

    assert service.progress_for(revision_id)["state"] == "failed"
    assert not service.page()["evaluation_authorized"]
