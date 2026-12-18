"""M13 gate: `/terminal` (PLAN section 7, M13).

The WebSocket needs the token cookie and the page's own Origin (A13.1, A13.2). Behind it, the command runs in a real
pty in the project folder (A13.3), follows the page's size (A13.4), and stops when the socket closes (A13.5). The
command comes from the settings (A13.6). The page shows it in the chat column (A13.7).
"""

import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from change_review.actions.terminal import terminal_command
from change_review.settings import ChatSettings, Settings, TerminalSettings
from helpers import TOKEN, scrollbar_flashes, watch_frames

pytestmark = pytest.mark.ai_generated

OWN = {"origin": "http://127.0.0.1", "cookie": f"cr_token={TOKEN}"}
# The full URL: with a path only, the test client's WebSocket says Host "testserver" and the host check refuses it.
URL = "ws://127.0.0.1/api/terminal"


def _read_until(socket: WebSocketTestSession, text: str) -> str:
    """Everything the terminal sent, up to and including `text` (the fake flushes every line)."""
    seen = ""
    while text not in seen:
        message = socket.receive()
        if message.get("bytes") is not None:
            seen += message["bytes"].decode("utf-8", errors="replace")
        elif message.get("text") is not None:
            seen += message["text"]
        else:
            pytest.fail(f"the terminal closed before {text!r}; it sent: {seen!r}")
    return seen


def _send(socket: WebSocketTestSession, data: str) -> None:
    socket.send_text(json.dumps({"type": "input", "data": data}))


def _refused(client: TestClient, headers: dict[str, str]) -> int:
    """The close code of a socket refused before it opens (a browser sees it as an HTTP 403 handshake)."""
    with pytest.raises(WebSocketDisconnect) as refused, client.websocket_connect(URL, headers=headers):
        pass
    return refused.value.code


# A13.1
def test_terminal_needs_token(client: TestClient, project: Path) -> None:
    code = _refused(client, {"origin": "http://127.0.0.1"})

    assert code == 1008
    assert not (project / ".change-review/terminal.pid").exists()


# A13.2
def test_terminal_refuses_other_origin(client: TestClient, project: Path) -> None:
    code = _refused(client, {"origin": "http://evil.example", "cookie": f"cr_token={TOKEN}"})

    assert code == 1008
    assert not (project / ".change-review/terminal.pid").exists()


# A13.3
def test_terminal_runs_in_pty(client: TestClient, project: Path) -> None:
    with client.websocket_connect(URL, headers=OWN) as socket:
        start = _read_until(socket, "cwd: ")
        _send(socket, "hello\r")
        seen = start + _read_until(socket, "you said: hello")

    assert "fake terminal ready" in start
    assert "tty: True" in start
    assert str(project.resolve()) in seen or str(project) in seen


# A13.4
def test_terminal_resize(client: TestClient) -> None:
    with client.websocket_connect(URL, headers=OWN) as socket:
        _read_until(socket, "cwd: ")
        socket.send_text(json.dumps({"type": "resize", "rows": 30, "cols": 100}))
        _send(socket, "size\r")
        answer = _read_until(socket, "100x30")

    assert "100x30" in answer


# A13.5
def test_terminal_close_stops_process(client: TestClient, project: Path) -> None:
    with client.websocket_connect(URL, headers=OWN) as socket:
        _read_until(socket, "fake terminal ready")
        pid = int((project / ".change-review/terminal.pid").read_text())

    deadline = time.monotonic() + 3
    while _alive(pid):
        if time.monotonic() > deadline:
            pytest.fail(f"the terminal's process {pid} still runs 3 s after the socket closed")
        time.sleep(0.05)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie still answers kill(0); `ps` tells it apart.
    state = os.popen(f"ps -o stat= -p {pid}").read().strip()
    return state != "" and not state.startswith("Z")


# A13.6
def test_terminal_command_default() -> None:
    claude = Settings(chat=ChatSettings(agent="claude"))
    pinned = Settings(chat=ChatSettings(agent="claude"), terminal=TerminalSettings(command=["x"]))

    assert terminal_command(claude, shell="/bin/zsh") == ["/bin/zsh"]
    assert terminal_command(claude, shell=None) == ["/bin/sh"]
    assert terminal_command(pinned, shell="/bin/zsh") == ["x"]


# A13.7
@pytest.mark.e2e
def test_e2e_slash_terminal(page: Page, live_server: str) -> None:
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")

    box.fill("/t")
    page.get_by_role("menuitem", name="/t", exact=True).click()

    terminal = page.get_by_role("region", name="Terminal")
    expect(terminal).to_contain_text("fake terminal ready")
    terminal.click()
    page.keyboard.type("hello")
    page.keyboard.press("Enter")
    expect(terminal).to_contain_text("you said: hello")
    page.get_by_role("button", name="Back to chat").click()
    expect(page.get_by_role("textbox", name="Message")).to_be_visible()
    expect(terminal).to_be_hidden()
    history = page.request.get(live_server.split("/?")[0] + "/api/chat/history").json()
    assert history == []


# A13.8
@pytest.mark.e2e
def test_e2e_terminal_kept_after_back_to_chat(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")
    box.fill("/t")
    box.press("Enter")
    terminal = page.get_by_role("region", name="Terminal")
    expect(terminal).to_contain_text("fake terminal ready")
    terminal.click()
    page.keyboard.type("first")
    page.keyboard.press("Enter")
    expect(terminal).to_contain_text("you said: first")
    pid = (project / ".change-review/terminal.pid").read_text()

    page.get_by_role("button", name="Back to chat").click()
    box.fill("/t")
    box.press("Enter")

    expect(terminal).to_contain_text("you said: first")
    terminal.click()
    page.keyboard.type("second")
    page.keyboard.press("Enter")
    expect(terminal).to_contain_text("you said: second")
    assert (project / ".change-review/terminal.pid").read_text() == pid  # the same process, not a new one


# user, 2026-12-09: switching chat <-> terminal must not move the column (the top bar kept one height)
@pytest.mark.e2e
def test_e2e_chat_and_terminal_same_top(page: Page, live_server: str) -> None:
    page.goto(live_server)
    chat = page.get_by_role("complementary", name="Chat")
    settings = chat.get_by_role("button", name="Chat settings")
    before = settings.bounding_box()
    box = page.get_by_role("textbox", name="Message")

    box.fill("/t")
    box.press("Enter")
    expect(page.get_by_role("region", name="Terminal")).to_contain_text("fake terminal ready")
    terminal_top = page.get_by_role("region", name="Terminal").bounding_box()
    page.get_by_role("button", name="Back to chat").click()
    expect(box).to_be_visible()
    log_top = page.get_by_role("log", name="Chat messages").bounding_box()

    after = settings.bounding_box()
    assert before is not None and after is not None
    assert terminal_top is not None and log_top is not None
    assert after["y"] == before["y"]
    assert after["height"] == before["height"]
    assert terminal_top["y"] == log_top["y"]


# A13.12 (user, 2026-12-09, round 7): opening the terminal flashes no scrollbar (xterm 6 shows its own bar on each
# write or resize, then fades it): the bar stays hidden until the mouse is on the terminal
@pytest.mark.e2e
def test_e2e_terminal_no_scroll_flash(page: Page, live_server: str) -> None:
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")
    box.fill("/t")
    page.mouse.move(0, 0)
    bar = ".xterm-scrollable-element > .scrollbar.vertical"

    frames = watch_frames(page, lambda: box.press("Enter"), selectors=[bar], ms=1200)

    terminal = page.get_by_role("region", name="Terminal")
    expect(terminal).to_contain_text("fake terminal ready")
    assert scrollbar_flashes(frames) == []
    assert max(frame["opacities"][0] or 0 for frame in frames) == 0
