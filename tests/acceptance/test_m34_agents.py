"""M34 gate: one chat for every agent (ACP, API, command), streamed smoothly, with a smooth page (PLAN M34).

No real AI runs (PLAN 4.3): tests/fixtures/fake_acp_agent.py speaks ACP, tests/fake_llm.py answers like a model API,
tests/fixtures/fake_agent.py is the command agent. Agents are "found" through a PATH of fake programs only.
"""

import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.chat import ask_chat
from change_review.actions.sources import open_work
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from fake_llm import fake_llm
from helpers import NOTES, TOKEN, login

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

FIXTURES = Path(__file__).parent.parent / "fixtures"
FAKE_ACP = FIXTURES / "fake_acp_agent.py"


def _chat_toml(project: Path, lines: str) -> None:
    """Replace the [chat] table of the sample project's change-review.toml."""
    toml = project / "change-review.toml"
    text = toml.read_text()
    start = text.index("[chat]")
    toml.write_text(text[:start] + "[chat]\n" + lines)


def _acp(project: Path) -> None:
    _chat_toml(project, f'kind = "acp"\ncommand = ["{sys.executable}", "{FAKE_ACP}"]\n')


def _events(body: str) -> list[tuple[str, dict[str, Any]]]:
    """An SSE body -> [("text", {"text": "Hel"}), ..., ("done", {})]."""
    events: list[tuple[str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        name = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line.removeprefix("event: ")
            if line.startswith("data: "):
                data = line.removeprefix("data: ")
        events.append((name, json.loads(data or "{}")))
    return events


def _tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, names: list[str]) -> None:
    """PATH is only a folder of fake programs `names`, with git linked in (the change comes from git)."""
    folder = tmp_path / "bin"
    folder.mkdir()
    for name in names:
        program = folder / name
        program.write_text("#!/bin/sh\necho fake\n")
        program.chmod(0o755)
    git = shutil.which("git")
    assert git is not None
    (folder / "git").symlink_to(git)
    monkeypatch.setenv("PATH", str(folder))


def _agent(settings: dict[str, Any], name: str) -> dict[str, Any]:
    for agent in settings["agents"]:
        if agent["name"] == name:
            return agent
    raise AssertionError(f"no agent {name} in {settings['agents']}")


# A34.1
def test_found_agents_listed(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _tools(tmp_path, monkeypatch, ["gemini"])
    login(client)

    settings = client.get("/api/settings/chat").json()

    assert _agent(settings, "gemini")["found"] is True
    assert _agent(settings, "opencode")["found"] is False
    assert _agent(settings, "opencode")["status"] == "not installed"


# A34.2
def test_acp_agent_streams_pieces(client: TestClient, project: Path) -> None:
    _acp(project)
    login(client)

    response = client.post("/api/chat", json={"message": "hello"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert _events(response.text) == [("text", {"text": "Hel"}), ("text", {"text": "lo"}), ("done", {})]


def test_acp_agent_may_edit(client: TestClient, project: Path) -> None:
    _acp(project)
    login(client)

    response = client.post("/api/chat", json={"message": "edit"})

    assert ("text", {"text": "permission: yes"}) in _events(response.text)


# A34.3
def test_api_agent_streams_pieces(client: TestClient, project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key")
    login(client)

    with fake_llm(["Hel", "lo"]) as url:
        _chat_toml(project, f'kind = "api"\nagent = "openai-api"\nmodel = "openai:fake-model"\nbase_url = "{url}"\n')
        response = client.post("/api/chat", json={"message": "hello"})

    events = _events(response.text)
    assert events[-1] == ("done", {})
    assert ("text", {"text": "Hel"}) in events
    assert ("text", {"text": "lo"}) in events
    assert _agent(client.get("/api/settings/chat").json(), "openai-api")["found"] is True


def test_api_agent_without_key(client: TestClient, project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    _chat_toml(project, 'kind = "api"\nagent = "openai-api"\nmodel = "openai:fake-model"\n')
    login(client)

    agent = _agent(client.get("/api/settings/chat").json(), "openai-api")
    response = client.post("/api/chat", json={"message": "hello"})

    assert agent["found"] is False
    assert agent["status"] == "needs OPENAI_API_KEY"
    assert response.status_code == 409
    assert "OPENAI_API_KEY" in response.json()["detail"]


# A34.4
def test_command_agent_streams_chunks(project: Path) -> None:
    started = time.monotonic()
    chunks = iter(ask_chat(open_work(project).context, "partial"))

    first = next(chunks)
    first_at = time.monotonic() - started
    rest = "".join(chunks)

    assert first == "thinking"
    assert first_at < 0.8
    assert rest.strip() == "done"


# A34.6
def test_stop_ends_acp_session(project: Path) -> None:
    (project / f"{NOTES}/004-maven-tests.review.json").unlink()
    (project / ".change-review").mkdir(exist_ok=True)
    (project / ".change-review/fake-notes").write_text("quiet")
    _acp(project)
    client = TestClient(
        create_app(AppDeps(context=open_work(project).context, token=TOKEN)), base_url="http://127.0.0.1"
    )
    login(client)

    client.post("/api/notes")
    time.sleep(1)
    asked_at = time.monotonic()
    client.delete("/api/notes")
    while client.get("/api/notes").json()["running"]:
        assert time.monotonic() - asked_at < 2, "the ACP agent still runs 2 s after Stop"
        time.sleep(0.05)

    assert client.get("/api/notes").json()["error"] == "Stopped."


def _send(page: Page, text: str) -> None:
    box = page.get_by_role("textbox", name="Message")
    box.fill(text)
    box.press("Enter")


def _answer(page: Page) -> Any:
    """The agent's last answer in the chat."""
    return page.get_by_role("log", name="Chat messages").get_by_role("article", name="Agent answer").last


# A34.5
@e2e
def test_e2e_pick_found_agent(
    page: Page, live_server: str, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _tools(tmp_path, monkeypatch, ["gemini"])
    page.goto(live_server)

    page.get_by_role("button", name="Chat settings").click()
    gemini = page.get_by_role("radio", name="Gemini CLI")
    expect(gemini).to_contain_text("ready")
    expect(page.get_by_role("radio", name="OpenCode")).to_contain_text("not installed")
    gemini.click()

    expect(gemini).to_have_attribute("aria-checked", "true")
    toml = project / "change-review.toml"
    deadline = time.monotonic() + 3
    while 'agent = "gemini"' not in toml.read_text():
        assert time.monotonic() < deadline, toml.read_text()
        time.sleep(0.05)
    assert 'kind = "acp"' in toml.read_text()
    advanced = page.get_by_role("group", name="Advanced")
    expect(advanced).not_to_have_attribute("open", "")
    advanced.get_by_text("Advanced").click()
    expect(advanced.get_by_role("textbox", name="Command")).to_have_value("gemini\n--acp")


# A34.7
@e2e
def test_e2e_half_markdown_no_raw_symbols(page: Page, live_server: str) -> None:
    page.goto(live_server)

    _send(page, "half-bold")
    answer = _answer(page)
    expect(answer).to_contain_text("Here is bo")

    expect(answer).not_to_contain_text("**")
    expect(answer.locator("strong", has_text="bold")).to_be_visible(timeout=5000)
    expect(answer).not_to_contain_text("**")


# A34.8
@e2e
def test_e2e_burst_is_paced(page: Page, live_server: str) -> None:
    page.goto(live_server)

    _send(page, "burst")
    answer = _answer(page)
    expect(answer).to_contain_text("word")
    page.wait_for_timeout(100)
    shown = len(answer.inner_text().strip())

    whole = ("word " * 60).strip()  # the 300 characters the agent sent, as the page shows them
    assert shown < len(whole), f"{shown} characters shown 100 ms after the first: the burst was not paced"
    expect(answer).to_have_text(whole, timeout=5000)


# A34.9
@e2e
def test_e2e_scroll_up_stops_following(page: Page, live_server: str) -> None:
    page.goto(live_server)
    log = page.get_by_role("log", name="Chat messages")

    _send(page, "long")
    expect(log).to_contain_text("line 40 of a long answer")  # by now the answer is taller than the chat
    log.hover()
    page.mouse.wheel(0, -2000)
    page.wait_for_timeout(300)
    top = log.evaluate("element => element.scrollTop")
    page.wait_for_timeout(600)

    assert log.evaluate("element => element.scrollTop") == top
    jump = page.get_by_role("button", name="Jump to latest")
    expect(jump).to_be_visible()
    jump.click()
    expect(log).to_contain_text("line 80 of a long answer", timeout=8000)
    page.wait_for_timeout(800)
    gap = log.evaluate("element => element.scrollHeight - element.scrollTop - element.clientHeight")
    assert gap < 4
    expect(jump).to_be_hidden()
