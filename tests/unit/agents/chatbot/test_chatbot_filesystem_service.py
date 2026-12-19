"""Verify authorized Chatbot filesystem selection and safe instance deletion."""

from pathlib import Path

import pytest

from project0.agents.chatbot.chatbot_dashboard_factory import create_chatbot_agent_ui_service
from project0.agents.chatbot.chatbot_filesystem_service import ChatbotFilesystemService
from project0.models.chatbot_models import ChatbotSourceType


def test_browse_and_validation_remain_within_authorized_roots(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    (allowed / "directory").mkdir()
    (allowed / "document.md").write_text("content", encoding="utf-8")
    service = ChatbotFilesystemService((str(allowed),))

    parent, entries = service.browse(str(allowed), include_files=True)

    assert parent is None
    assert {item.name for item in entries} == {"directory", "document.md"}
    assert service.validate(str(allowed / "directory"), require_directory=True).is_dir()
    with pytest.raises(ValueError, match="outside authorized"):
        service.validate(str(tmp_path), require_directory=True)


def test_instance_name_with_spaces_creates_child_and_new_request_preserves_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(tmp_path))
    service = create_chatbot_agent_ui_service()

    instance_id, _ = service.create_instance("My Assistant", str(tmp_path))
    directory = tmp_path / "My Assistant"
    assert directory.is_dir()

    service.new_request()

    assert service.state.selected_instance_id is None
    assert directory.is_dir()
    assert (directory / "instance.json").is_file()


def test_instance_deletion_requires_exact_name_and_closed_instance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(tmp_path))
    service = create_chatbot_agent_ui_service()
    instance_id, _ = service.create_instance("Delete Me", str(tmp_path))
    directory = tmp_path / "Delete Me"

    with pytest.raises(ValueError, match="Close"):
        service.delete_instance(str(directory), "Delete Me")
    service.close_instance(instance_id)
    with pytest.raises(ValueError, match="confirmation"):
        service.delete_instance(str(directory), "Wrong")

    assert service.delete_instance(str(directory), "Delete Me") == "Delete Me"
    assert not directory.exists()


def test_path_traversal_instance_names_are_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(tmp_path))
    service = create_chatbot_agent_ui_service()

    for name in ("../escape", "nested/name", ".."):
        with pytest.raises(ValueError, match="valid directory name"):
            service.create_instance(name, str(tmp_path))


def test_symbolic_link_selection_is_rejected(
    tmp_path: Path,
) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)

    with pytest.raises(ValueError, match="Symbolic-link"):
        ChatbotFilesystemService((str(tmp_path),)).validate(
            str(link), require_directory=True
        )


def test_dashboard_derives_file_directory_and_url_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = tmp_path / "guide.md"
    document.write_text("guide", encoding="utf-8")
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(tmp_path))
    service = create_chatbot_agent_ui_service()

    file_source = service.define_source(ChatbotSourceType.FILE, str(document))
    directory_source = service.define_source(ChatbotSourceType.DIRECTORY, str(tmp_path))
    website_source = service.define_source(
        ChatbotSourceType.WEBSITE, "https://example.test/docs/start?view=full#part"
    )

    assert file_source.boundary == str(tmp_path)
    assert directory_source.boundary == str(tmp_path)
    assert website_source.boundary == "https://example.test/docs/start"
    with pytest.raises(ValueError, match="not supported"):
        unsupported = tmp_path / "data.bin"
        unsupported.write_bytes(b"data")
        service.define_source(ChatbotSourceType.FILE, str(unsupported))
