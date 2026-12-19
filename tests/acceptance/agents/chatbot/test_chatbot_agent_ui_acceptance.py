"""Browser acceptance checks for the Chatbot Agent Dashboard work area."""

from pathlib import Path

from playwright.sync_api import Page, expect


def test_chatbot_agent_page_is_available_from_dashboard(page: Page) -> None:
    page.goto("http://127.0.0.1:8001/agents/chatbot")
    expect(page.get_by_role("heading", name="Chatbot Agent")).to_be_visible()
    expect(page.get_by_role("heading", name="Chatbot instances")).to_be_visible()
    expect(page.get_by_role("button", name="Create instance")).to_be_visible()


def test_chatbot_source_rows_are_dynamic(page: Page, tmp_path: Path) -> None:
    page.goto("http://127.0.0.1:8001/agents/chatbot")
    page.get_by_label("Name").fill("Acceptance Assistant")
    page.get_by_label("Destination directory").fill(str(tmp_path / "acceptance"))
    page.get_by_role("button", name="Create instance").click()
    expect(page.locator(".source-row")).to_have_count(2)
    page.get_by_role("button", name="Add source").click()
    expect(page.locator(".source-row")).to_have_count(3)
    page.locator(".remove-source").last.click()
    expect(page.locator(".source-row")).to_have_count(2)


def test_unprepared_revision_cannot_start_conversation(page: Page, tmp_path: Path) -> None:
    page.goto("http://127.0.0.1:8001/agents/chatbot")
    page.get_by_label("Name").fill("Lifecycle Assistant")
    page.get_by_label("Destination directory").fill(str(tmp_path / "lifecycle"))
    page.get_by_role("button", name="Create instance").click()
    expect(page.get_by_role("heading", name="Conversation")).not_to_be_visible()
