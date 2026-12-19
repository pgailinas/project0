"""Verify Chatbot Agent registration in the shared Dashboard."""

from fastapi.testclient import TestClient

from project0.agents.chatbot.chatbot_dashboard_factory import create_chatbot_agent_ui_service
from project0.dashboard.dashboard_app import create_dashboard_app


def test_dashboard_registers_chatbot_navigation_routes_and_assets(
    monkeypatch, tmp_path,
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(tmp_path))
    service = create_chatbot_agent_ui_service()
    application = create_dashboard_app(chatbot_agent_ui_service=service)
    client = TestClient(application)

    home = client.get("/")
    chatbot = client.get("/agents/chatbot")

    assert home.status_code == 200
    assert "/agents/chatbot" in home.text
    assert chatbot.status_code == 200
    assert "Chatbot Agent" in chatbot.text
    assert chatbot.text.count('class="source-row"') == 0
    assert 'name="instance-operation" value="create" checked' not in chatbot.text
    assert 'name="instance-operation" value="open" checked' not in chatbot.text
    assert 'name="instance-operation" value="delete" checked' not in chatbot.text
    assert "Create or open a chatbot instance, prepare authoritative knowledge sources" in chatbot.text
    browser = client.get("/agents/chatbot/filesystem", params={"path": str(tmp_path)})
    assert browser.status_code == 200
    created = client.post(
        "/agents/chatbot/instances",
        data={
            "name": "Dashboard Assistant",
            "parent_directory": str(tmp_path),
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert created.text.count('class="source-row"') == 1
    assert "/agents/chatbot/css/chatbot_agent.css" in created.text
    assert "New Request" in created.text
    assert "Agent Docs" in created.text
    assert ">Models<" in created.text
    assert ">Embedding<" in created.text
    assert ">Generation<" in created.text
    assert ">Assessment<" in created.text
    assert "Runtime configuration" not in created.text
    assert "Advanced Configuration" in created.text
    assert "Prepare Knowledge" in created.text
    for source_label in (
        "Document", "Document Directory", "Web Page", "Website",
        "Repository File", "Repository Directory",
    ):
        assert source_label in created.text


def test_chatbot_registration_does_not_replace_existing_agent_routes(
    monkeypatch, tmp_path,
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    monkeypatch.setenv("PROJECT0_CHATBOT_FILESYSTEM_ROOTS", str(tmp_path))
    application = create_dashboard_app(
        chatbot_agent_ui_service=create_chatbot_agent_ui_service()
    )
    client = TestClient(application)

    chatbot = client.get("/agents/chatbot")
    dashboard = client.get("/")
    status = client.get("/api/status")

    assert chatbot.status_code == 200
    assert "prepare authoritative knowledge sources" in chatbot.text
    assert dashboard.status_code == 200
    assert "Project Overview" in dashboard.text
    assert "status-model-embedding" not in dashboard.text
    assert 'id="system-status-llm-model"' in dashboard.text
    assert status.status_code == 200
    assert status.json()["status"] == "available"
