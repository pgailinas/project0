"""Verify portable, integrity-checked Chatbot instance persistence."""

from pathlib import Path
import json

import pytest

from project0.agents.chatbot.chatbot_dashboard_factory import create_chatbot_agent_ui_service
from project0.agents.chatbot.chatbot_instance_store import ChatbotInstanceStoreError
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


def test_prepared_instance_reopens_without_regenerating_embeddings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "guide.md"
    source.write_text("# Guide\nPersistent authoritative evidence.", encoding="utf-8")
    directory = tmp_path / "portable-instance"
    first = _service(monkeypatch, tmp_path)
    instance_id, revision_id = first.create_instance("portable-instance", str(tmp_path))
    first.prepare(instance_id, revision_id, (
        ChatbotSourceDefinition(
            ChatbotSourceType.LOCAL_DOCUMENT, str(source), str(tmp_path)
        ),
    ))
    expected = first.state.preparation_by_revision[revision_id].embeddings.representations
    first.authorize_evaluation(instance_id, revision_id)
    first.ask(
        instance_id,
        revision_id,
        "What evidence is available?",
        RetrievalMethod.LEXICAL,
        SemanticComparisonMetric.COSINE,
        1,
        1,
        InferenceModelConfiguration(model_name="qwen2.5:7b"),
        InferenceModelConfiguration(model_name="gemma3:4b"),
    )
    first.close_instance(instance_id)

    reopened = _service(monkeypatch, tmp_path)
    reopened_id, reopened_revision = reopened.open_instance(str(directory))

    assert (reopened_id, reopened_revision) == (instance_id, revision_id)
    assert reopened.state.preparation_by_revision[revision_id].embeddings.representations == expected
    conversation = reopened.page()["conversation"]
    assert len(conversation) == 1
    assert conversation[0]["result"].revision_id == revision_id


def test_instance_is_relocatable_and_detects_corrupted_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "instance"
    service = _service(monkeypatch, tmp_path)
    instance_id, revision_id = service.create_instance("instance", str(tmp_path))
    service.close_instance(instance_id)
    relocated = tmp_path / "mounted-drive" / "instance"
    relocated.parent.mkdir()
    directory.rename(relocated)
    assert _service(monkeypatch, tmp_path).open_instance(str(relocated)) == (instance_id, revision_id)

    manifest = json.loads(
        (relocated / "instance.json").read_text(encoding="utf-8")
    )
    artifact = relocated / manifest["artifacts"][revision_id]["path"]
    artifact.write_text("{}", encoding="utf-8")
    with pytest.raises(ChatbotInstanceStoreError, match="integrity"):
        _service(monkeypatch, tmp_path).open_instance(str(relocated))


def test_create_does_not_overwrite_existing_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "occupied"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(ChatbotInstanceStoreError, match="not overwritten"):
        _service(monkeypatch, tmp_path).create_instance("occupied", str(tmp_path))
    assert (destination / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_conflicting_writer_lock_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "instance"
    service = _service(monkeypatch, tmp_path)
    instance_id, _ = service.create_instance("instance", str(tmp_path))
    (directory / ".instance.lock").write_text("other writer", encoding="utf-8")

    with pytest.raises(ChatbotInstanceStoreError, match="Another process"):
        service.close_instance(instance_id)
