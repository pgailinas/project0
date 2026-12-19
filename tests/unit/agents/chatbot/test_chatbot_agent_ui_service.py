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


def _service(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    return create_chatbot_agent_ui_service()


def test_prepares_authorizes_and_converses_with_isolated_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service(monkeypatch)
    source = tmp_path / "guide.md"
    source.write_text("# Guide\nProject0 uses authoritative evidence.", encoding="utf-8")
    instance_id, revision_id = service.create_instance(
        "Assistant", str(tmp_path / "assistant-instance")
    )

    preparation = service.prepare(
        instance_id,
        revision_id,
        (
            ChatbotSourceDefinition(
                ChatbotSourceType.LOCAL_DOCUMENT,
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

    replacement_id = service.create_revision(instance_id)
    assert service.page()["selected_revision_id"] == replacement_id
    assert service.page()["conversation"] == ()


def test_preparation_failure_is_structured_and_does_not_authorize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service(monkeypatch)
    instance_id, revision_id = service.create_instance(
        "Assistant", str(tmp_path / "assistant-instance")
    )
    outside = tmp_path.parent / "outside.md"

    with pytest.raises(ValueError, match="No source snapshots"):
        service.prepare(
            instance_id,
            revision_id,
            (
                ChatbotSourceDefinition(
                    ChatbotSourceType.LOCAL_DOCUMENT,
                    str(outside),
                    str(tmp_path),
                ),
            ),
        )

    assert service.progress_for(revision_id)["state"] == "failed"
    assert not service.page()["evaluation_authorized"]
