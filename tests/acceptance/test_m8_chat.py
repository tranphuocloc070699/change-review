"""M8 gate: ask a CLI agent about the change; its edits show in the diff (PLAN section 7, M8; M27).

Every test uses tests/fixtures/fake_agent.py (the sample project's change-review.toml points at it): no real AI runs.
"""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.chat import ask_chat
from change_review.actions.review_context import ReviewContext
from change_review.actions.sources import open_commit, open_work
from change_review.core.chat_prompt import EDIT_RULE, READ_ONLY_RULE
from change_review.core.errors import ActionRefused
from helpers import NOTES, commit_all, login

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"
HISTORY = ".change-review/chat/work-004.jsonl"


def _context(project: Path) -> ReviewContext:
    return open_work(project).context


def _ask(project: Path, message: str) -> str:
    return "".join(ask_chat(_context(project), message))


# A8.1
def test_prompt_has_files_and_rule(project: Path) -> None:
    prompt = _ask(project, "echo-prompt")

    assert "docs/pieces/README.md" in prompt
    assert f"{NOTES}/004-maven-tests.md" in prompt
    assert REVIEW in prompt
    assert "`src/app/maven.py`" in prompt
    assert "`src/app/base.py`" in prompt  # every changed file
    assert EDIT_RULE in prompt
    assert prompt.rstrip().endswith("echo-prompt")


def test_chat_edits_the_project_file(project: Path) -> None:
    _ask(project, "edit src/app/maven.py")

    assert (project / "src/app/maven.py").read_text().startswith("# rewritten in chat\n")


def test_commit_is_read_only_for_the_chat(project: Path) -> None:
    commit_all(project, "Add MavenAdapter")

    prompt = "".join(ask_chat(open_commit(project, "HEAD").context, "echo-prompt"))

    assert EDIT_RULE not in prompt
    assert READ_ONLY_RULE.split("{folder}")[0] in prompt
    assert "`.change-review/worktrees/commit-" in prompt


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
    code = page.get_by_role("article", name="src/app/maven.py").get_by_role("group", name="Code")
    expect(code.locator("[data-sign]").first).to_be_visible()
    expect(code).not_to_contain_text("# rewritten in chat")

    _send(page, "edit src/app/maven.py")

    expect(code.locator("[data-sign='+']").filter(has_text="# rewritten in chat")).to_have_count(1)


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


def test_history_file_is_json_lines(project: Path) -> None:
    _ask(project, "hello")

    lines = (project / HISTORY).read_text().splitlines()
    assert json.loads(lines[0])["role"] == "user"
    assert json.loads(lines[1])["role"] == "agent"
