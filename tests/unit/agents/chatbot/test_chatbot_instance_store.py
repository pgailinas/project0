"""Verify portable, integrity-checked Chatbot instance persistence."""

from pathlib import Path
import json

import pytest

from project0.agents.chatbot.chatbot_dashboard_factory import create_chatbot_agent_ui_service
from project0.agents.chatbot.chatbot_instance_store import ChatbotInstanceStoreError
from project0.models.chatbot_models import ChatbotSourceDefinition, ChatbotSourceType


def _service(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    return create_chatbot_agent_ui_service()


def test_prepared_instance_reopens_without_regenerating_embeddings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "guide.md"
    source.write_text("# Guide\nPersistent authoritative evidence.", encoding="utf-8")
    directory = tmp_path / "portable-instance"
    first = _service(monkeypatch)
    instance_id, revision_id = first.create_instance("Portable", str(directory))
    first.prepare(instance_id, revision_id, (
        ChatbotSourceDefinition(
            ChatbotSourceType.LOCAL_DOCUMENT, str(source), str(tmp_path)
        ),
    ))
    expected = first.state.preparation_by_revision[revision_id].embeddings.representations
    first.close_instance(instance_id)

    reopened = _service(monkeypatch)
    reopened_id, reopened_revision = reopened.open_instance(str(directory))

    assert (reopened_id, reopened_revision) == (instance_id, revision_id)
    assert reopened.state.preparation_by_revision[revision_id].embeddings.representations == expected


def test_instance_is_relocatable_and_detects_corrupted_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "instance"
    service = _service(monkeypatch)
    instance_id, revision_id = service.create_instance("Portable", str(directory))
    service.close_instance(instance_id)
    relocated = tmp_path / "mounted-drive" / "instance"
    relocated.parent.mkdir()
    directory.rename(relocated)
    assert _service(monkeypatch).open_instance(str(relocated)) == (instance_id, revision_id)

    manifest = json.loads(
        (relocated / "instance.json").read_text(encoding="utf-8")
    )
    artifact = relocated / manifest["artifacts"][revision_id]["path"]
    artifact.write_text("{}", encoding="utf-8")
    with pytest.raises(ChatbotInstanceStoreError, match="integrity"):
        _service(monkeypatch).open_instance(str(relocated))


def test_create_does_not_overwrite_existing_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "occupied"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(ChatbotInstanceStoreError, match="not overwritten"):
        _service(monkeypatch).create_instance("Unsafe", str(destination))
    assert (destination / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_conflicting_writer_lock_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "instance"
    service = _service(monkeypatch)
    instance_id, _ = service.create_instance("Locked", str(directory))
    (directory / ".instance.lock").write_text("other writer", encoding="utf-8")

    with pytest.raises(ChatbotInstanceStoreError, match="Another process"):
        service.close_instance(instance_id)
