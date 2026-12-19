"""Browser acceptance checks for the Chatbot Agent Dashboard work area."""

from pathlib import Path
from uuid import uuid4

from playwright.sync_api import Page, expect


def _authorized_parent(page: Page) -> str:
    response = page.request.get("http://127.0.0.1:8001/agents/chatbot/filesystem")
    assert response.ok
    value = response.json()["path"]
    assert value, "Chatbot acceptance tests require an authorized filesystem root."
    return str(value)


def _delete_instance(page: Page, directory: str, name: str) -> None:
    page.get_by_role("button", name="New Request").click()
    response = page.request.post(
        "http://127.0.0.1:8001/agents/chatbot/delete",
        form={"instance_directory": directory, "confirmation_name": name},
    )
    assert response.ok


def test_chatbot_agent_page_is_available_from_dashboard(page: Page) -> None:
    page.goto("http://127.0.0.1:8001/agents/chatbot")
    expect(page.get_by_role("heading", name="Chatbot Agent")).to_be_visible()
    expect(page.get_by_role("heading", name="Chatbot Instance")).to_be_visible()
    expect(page.get_by_label("Create New Instance")).not_to_be_checked()
    expect(page.get_by_label("Open Existing Instance")).not_to_be_checked()
    expect(page.get_by_label("Delete Existing Instance")).not_to_be_checked()


def test_chatbot_source_rows_are_dynamic(page: Page) -> None:
    page.goto("http://127.0.0.1:8001/agents/chatbot")
    parent = _authorized_parent(page)
    name = f"Acceptance Assistant {uuid4()}"
    page.get_by_label("Create New Instance").check()
    page.get_by_label("Instance Name", exact=True).fill(name)
    page.get_by_label("Parent Directory").evaluate(
        "(element, value) => element.value = value", parent
    )
    page.get_by_role("button", name="Create instance").click()
    expect(page.locator(".source-row")).to_have_count(1)
    page.get_by_role("button", name="Add source").click()
    expect(page.locator(".source-row")).to_have_count(2)
    page.locator(".remove-source").last.click()
    expect(page.locator(".source-row")).to_have_count(1)
    _delete_instance(page, str(Path(parent) / name), name)


def test_unprepared_revision_cannot_start_conversation(page: Page) -> None:
    page.goto("http://127.0.0.1:8001/agents/chatbot")
    parent = _authorized_parent(page)
    name = f"Lifecycle Assistant {uuid4()}"
    page.get_by_label("Create New Instance").check()
    page.get_by_label("Instance Name", exact=True).fill(name)
    page.get_by_label("Parent Directory").evaluate(
        "(element, value) => element.value = value", parent
    )
    page.get_by_role("button", name="Create instance").click()
    expect(page.get_by_role("heading", name="Conversation")).not_to_be_visible()
    _delete_instance(page, str(Path(parent) / name), name)
