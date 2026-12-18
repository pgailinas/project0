"""Verify Chatbot Agent registration in the shared Dashboard."""

from fastapi.testclient import TestClient

from project0.agents.chatbot.chatbot_dashboard_factory import create_chatbot_agent_ui_service
from project0.dashboard.dashboard_app import create_dashboard_app


def test_dashboard_registers_chatbot_navigation_routes_and_assets(
    monkeypatch,
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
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
    created = client.post(
        "/agents/chatbot/instances",
        data={"name": "Dashboard Assistant"},
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert created.text.count('class="source-row"') == 2
    assert "/agents/chatbot/css/chatbot_agent.css" in created.text


def test_chatbot_registration_does_not_replace_existing_agent_routes(
    monkeypatch,
) -> None:
    monkeypatch.setenv("PROJECT0_CHATBOT_PROVIDER", "stub")
    application = create_dashboard_app(
        chatbot_agent_ui_service=create_chatbot_agent_ui_service()
    )
    client = TestClient(application)

    chatbot = client.get("/agents/chatbot")
    dashboard = client.get("/")
    status = client.get("/api/status")

    assert chatbot.status_code == 200
    assert "Prepare authoritative sources" in chatbot.text
    assert dashboard.status_code == 200
    assert "Project Overview" in dashboard.text
    assert status.status_code == 200
    assert status.json()["status"] == "available"
