"""M8 gate: ask a CLI agent about the change; its edits show on the card (PLAN section 7, M8).

Every test uses tests/fixtures/fake_agent.py (the sample project's change-review.toml points at it): no real AI runs.
"""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.chat import ask_chat
from change_review.actions.review_context import ReviewContext, open_review
from change_review.actions.step_actions import move_step
from change_review.core.chat_prompt import EDIT_RULE, build_chat_prompt
from change_review.core.errors import ActionRefused, StepNotFound
from change_review.core.models import Review
from helpers import NOTES, login, review_json, step

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"
HISTORY = ".change-review/chat/004.jsonl"


def _context(project: Path) -> ReviewContext:
    return open_review(project, "004")


def _ask(project: Path, message: str, step_id: str | None = None) -> str:
    return "".join(ask_chat(_context(project), message, step_id))


def _review(project: Path) -> Review:
    return Review.model_validate_json((project / REVIEW).read_text())


def _accept(project: Path, step_id: str) -> None:
    context = _context(project)
    move_step(context, step_id, "accept", context.store.load(context.review_path).version)


# A8.1
def test_prompt_has_files_and_rule(project: Path) -> None:
    prompt = build_chat_prompt(
        prompt_text="You answer questions about one change.",
        review=_review(project),
        review_file=REVIEW,
        goal_files=["docs/pieces/README.md"],
        ai_dir="docs/project-files",
        step_id="maven",
        history=[],
        message="why a parser?",
    )

    assert "docs/pieces/README.md" in prompt
    assert f"{NOTES}/004-maven-tests.md" in prompt
    assert REVIEW in prompt
    assert "docs/project-files/src/app/maven.py" in prompt
    assert "docs/project-files/src/app/base.py" not in prompt  # only the pointed step
    assert EDIT_RULE in prompt
    assert prompt.rstrip().endswith("why a parser?")


# A8.2
def test_chat_runs_in_project(project: Path) -> None:
    answer = _ask(project, "hello")

    assert "**Hi**" in answer
    assert str(project) in answer


# A8.3
def test_chat_streams(project: Path) -> None:
    started = time.monotonic()
    chunks = ask_chat(_context(project), "slow")

    first = next(iter(chunks))
    first_at = time.monotonic() - started
    rest = "".join(chunks)

    assert "line 1" in first
    assert first_at < 0.6
    assert "line 3" in rest


# A8.4
def test_chat_prompt_via_stdin(project: Path) -> None:
    toml = project / "change-review.toml"
    toml.write_text(toml.read_text().replace(', "{prompt}"]', "]"))

    answer = _ask(project, "echo-prompt")

    assert "echo-prompt" in answer
    assert "Files to read:" in answer


# A8.5
def test_chat_edit_with_note(project: Path) -> None:
    _accept(project, "maven")
    edits_before = len(_review(project).steps[1].edits)

    _ask(project, "edit-note maven")

    maven = _review(project).steps[1]
    assert maven.status == "open"
    assert len(maven.edits) == edits_before + 1
    assert maven.edits[-1].what == "rewrote it in chat"


# A8.6
def test_chat_edit_safety_net(project: Path) -> None:
    _accept(project, "maven")

    _ask(project, "edit-silent maven")

    maven = _review(project).steps[1]
    assert maven.status == "open"
    assert maven.edits[-1].what == "changed in chat (no note given)"


# A8.7
def test_chat_touch_project_warns(project: Path) -> None:
    answer = _ask(project, "touch-project")

    assert answer.rstrip().endswith("Warning: the chat agent changed project files: src/app/maven.py")


# A8.8
def test_chat_agent_not_found(client: TestClient, project: Path) -> None:
    (project / "change-review.toml").write_text('[chat]\ncommand = ["no-such-agent", "{prompt}"]\n')
    login(client)

    response = client.post("/api/chat", json={"message": "hello"})

    assert response.status_code == 409
    assert "no-such-agent not found" in response.json()["detail"]
    assert "Chat settings" in response.json()["detail"]


# A8.9
def test_chat_timeout(project: Path) -> None:
    toml = project / "change-review.toml"
    toml.write_text(toml.read_text() + "timeout = 1\n")
    started = time.monotonic()

    answer = _ask(project, "sleep 5")

    assert time.monotonic() - started < 4
    assert "longer than 1s" in answer.rstrip().splitlines()[-1]


# A8.10
def test_chat_history(client: TestClient, project: Path) -> None:
    _ask(project, "hello")
    _ask(project, "slow")
    assert len((project / HISTORY).read_text().splitlines()) == 4

    third = _ask(project, "echo-prompt")

    assert "hello" in third
    assert "**Hi** from the fake agent" in third
    assert "line 3" in third
    login(client)
    assert len(client.get("/api/chat/history").json()) == 6
    assert client.delete("/api/chat/history").status_code == 204
    assert (project / HISTORY).read_text() == ""


# A8.11
def test_chat_settings_round_trip(client: TestClient, project: Path) -> None:
    login(client)
    command = ["claude", "-p", "{prompt}", "--permission-mode", "acceptEdits"]

    saved = client.put("/api/settings/chat", json={"agent": "claude", "command": command, "prompt": "Be short."})

    assert saved.status_code == 200
    again = client.get("/api/settings/chat").json()
    assert again["agent"] == "claude"
    assert again["command"] == command
    assert again["prompt"] == "Be short."
    assert "docs/pieces/README.md" in again["files"]
    toml = (project / "change-review.toml").read_text()
    assert "# The fake agent: the chat tests never call a real AI." in toml
    assert 'test_command = ["' in toml


# A8.17
def test_chat_old_change_refused(client: TestClient, project: Path) -> None:
    (project / NOTES / "010-later.review.json").write_text(review_json(change="010", steps=[step()]))
    login(client)

    response = client.post("/api/chat", json={"message": "touch-project"})

    assert response.status_code == 409
    assert "010" in response.json()["detail"]
    assert (project / "src/app/maven.py").read_text() == (project / "docs/project-files/src/app/maven.py").read_text()


def test_unknown_step_is_refused(project: Path) -> None:
    with pytest.raises(StepNotFound, match="nope"):
        ask_chat(_context(project), "hello", "nope")


def test_refusal_comes_before_streaming(project: Path) -> None:
    (project / "change-review.toml").write_text('[chat]\ncommand = ["no-such-agent"]\n')

    with pytest.raises(ActionRefused):
        ask_chat(_context(project), "hello")  # raised at the call, not at the first chunk


def _send(page: Page, text: str) -> None:
    box = page.get_by_role("textbox", name="Message")
    box.fill(text)
    box.press("Enter")


# A8.12
@pytest.mark.e2e
def test_e2e_chat_answer(page: Page, live_server: str) -> None:
    page.goto(live_server)

    _send(page, "hello")

    expect(page.locator("strong", has_text="Hi")).to_be_visible()


# A8.13
@pytest.mark.e2e
def test_e2e_chat_edit_updates_card(page: Page, live_server: str) -> None:
    page.goto(live_server)
    card = page.get_by_role("article", name="MavenAdapter")
    card.get_by_role("button", name="Accept: copy into the project").click()
    expect(card.get_by_text("Copied to project", exact=True)).to_be_visible()

    _send(page, "edit-silent maven")

    expect(card.get_by_text("changed in chat (no note given)")).to_be_visible()
    expect(card.get_by_role("button", name="Accept: copy into the project")).to_be_visible()
    expect(page.get_by_role("button", name="Done, send to agent")).to_be_disabled()


# A8.14
@pytest.mark.e2e
def test_e2e_slash_menu(page: Page, live_server: str) -> None:
    page.goto(live_server)
    _send(page, "hello")
    expect(page.locator("strong", has_text="Hi")).to_be_visible()

    page.get_by_role("textbox", name="Message").fill("/")
    page.get_by_role("menuitem", name="/clear").click()

    expect(page.locator("strong", has_text="Hi")).to_have_count(0)


# A8.15
@pytest.mark.e2e
def test_e2e_resize_chat(page: Page, live_server: str) -> None:
    page.goto(live_server)
    edge = page.get_by_role("separator", name="Resize the chat panel")
    chat = page.get_by_role("complementary", name="Chat")
    start = chat.bounding_box()
    box = edge.bounding_box()
    assert start is not None
    assert box is not None

    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 - 100, box["y"] + box["height"] / 2, steps=5)
    page.mouse.up()
    dragged = chat.bounding_box()
    assert dragged is not None
    assert dragged["width"] > start["width"] + 50

    edge.focus()
    for _ in range(50):
        edge.press("ArrowLeft")
    expect(edge).to_have_attribute("aria-valuenow", "640")
    for _ in range(80):
        edge.press("ArrowRight")
    expect(edge).to_have_attribute("aria-valuenow", "200")


# A8.16
@pytest.mark.e2e
def test_e2e_ask_about_step(page: Page, live_server: str) -> None:
    page.goto(live_server)

    card = page.get_by_role("article", name="Register the adapter")
    card.get_by_role("button", name="Ask about this step").click()
    expect(page.get_by_role("button", name="Stop asking about init")).to_be_visible()
    _send(page, "echo-prompt")

    expect(page.get_by_role("log", name="Chat messages")).to_contain_text("docs/project-files/src/app/__init__.py")


def test_history_file_is_json_lines(project: Path) -> None:
    _ask(project, "hello")

    lines = (project / HISTORY).read_text().splitlines()
    assert json.loads(lines[0])["role"] == "user"
    assert json.loads(lines[1])["role"] == "agent"
