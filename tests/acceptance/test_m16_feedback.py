"""M16 gate: tests run in `test_folder`, `/t` and Ctrl+`, a bigger chat input that takes files (PLAN section 7, M16).

Undo (A16.1-A16.6) went with Accept in M27. A16.7 goes through the actions on the sample project; A16.8-A16.9 through
the API; A16.10-A16.12 in a browser.
"""

import dataclasses
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.review_context import ReviewContext
from change_review.actions.run_tests import run_tests
from change_review.actions.sources import open_work
from change_review.core.errors import ActionRefused, BadSettings
from change_review.settings import load_settings
from helpers import login

pytestmark = pytest.mark.ai_generated

SUB = "src"  # a test_folder below the project root
FAKE_TESTS = str(Path(__file__).parents[1] / "fixtures/fake_tests.py")
ATTACHMENTS = ".change-review/chat/attachments/work-004"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32  # enough of a PNG for a file chip


def _context(project: Path) -> ReviewContext:
    return open_work(project).context


def _run_in(project: Path, test_folder: str | None) -> str:
    folder_line = "" if test_folder is None else f'test_folder = "{test_folder}"\n'
    command = f'["{sys.executable}", "{FAKE_TESTS}", "where"]'
    (project / "change-review.toml").write_text(f"test_command = {command}\n{folder_line}")
    context = _context(project)
    return run_tests(dataclasses.replace(context, settings=load_settings(project))).output


# A16.7
def test_run_tests_in_test_folder(project: Path) -> None:
    in_sub = _run_in(project, SUB)
    in_root = _run_in(project, None)

    assert f"folder: {(project / SUB).resolve()}" in in_sub
    assert f"folder: {project.resolve()}\n" in in_root + "\n"
    (project / "change-review.toml").write_text('test_folder = "../x"\n')
    with pytest.raises(BadSettings):
        load_settings(project)
    with pytest.raises(ActionRefused, match="nope"):
        _run_in(project, "nope")


# A17.1
@pytest.mark.skipif(shutil.which("just") is None, reason="needs just")
def test_just_runs_in_test_folder_with_the_root_justfile(project: Path) -> None:
    (project / "justfile").write_text("where:\n    pwd\n")
    (project / "change-review.toml").write_text(f'test_command = ["just", "where"]\ntest_folder = "{SUB}"\n')
    context = _context(project)

    output = run_tests(dataclasses.replace(context, settings=load_settings(project))).output

    lines = output.strip().splitlines()
    assert Path(lines[-1]).resolve() == (project / SUB).resolve()
    assert lines[0] == f"(no justfile in {SUB}: used the one in ., and ran in {SUB})"


def _upload(client: TestClient, name: str, data: bytes) -> dict:
    response = client.post(
        f"/api/chat/attachments?name={name}",
        content=data,
        headers={"Content-Type": "application/octet-stream"},
    )
    return {"status": response.status_code, "body": response.json()}


# A16.8
def test_attachment_saved_and_in_prompt(client: TestClient, project: Path) -> None:
    login(client)

    uploaded = _upload(client, "shot.png", PNG)
    path = uploaded["body"]["path"]
    answer = client.post("/api/chat", json={"message": "echo-prompt", "attachments": [path]})

    assert uploaded["status"] == 200
    assert uploaded["body"]["name"] == "shot.png"
    assert path.startswith(f"{ATTACHMENTS}/")
    assert (project / path).read_bytes() == PNG
    assert answer.status_code == 200
    assert "Attached files" in answer.text
    assert path in answer.text
    history = client.get("/api/chat/history").json()
    assert history[0]["attachments"] == [path]


# A16.9
def test_attachment_refusals(client: TestClient) -> None:
    login(client)

    too_big = _upload(client, "big.bin", b"x" * (20 * 1024 * 1024 + 1))
    not_ours = client.post("/api/chat", json={"message": "hello", "attachments": ["src/app/maven.py"]})

    assert too_big["status"] == 413
    assert not_ours.status_code == 422


# A16.10
@pytest.mark.e2e
def test_e2e_t_and_ctrl_backquote(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")

    box.fill("/t")
    box.press("Enter")
    terminal = page.get_by_role("region", name="Terminal")
    expect(terminal).to_contain_text("fake terminal ready")
    pid = (project / ".change-review/terminal.pid").read_text()
    terminal.click()
    page.keyboard.press("Control+Backquote")

    expect(box).to_be_focused()
    expect(terminal).to_be_hidden()
    page.keyboard.press("Control+Backquote")
    expect(terminal).to_be_visible()
    page.keyboard.type("again")
    page.keyboard.press("Enter")
    expect(terminal).to_contain_text("you said: again")
    assert "`" not in (terminal.text_content() or "")  # the shortcut never reached the shell
    assert (project / ".change-review/terminal.pid").read_text() == pid


# A16.11
@pytest.mark.e2e
def test_e2e_input_grows(page: Page, live_server: str) -> None:
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")
    line = float(box.evaluate("(el) => parseFloat(getComputedStyle(el).lineHeight)"))
    start = box.bounding_box()
    assert start is not None
    assert start["height"] >= 3 * line - 1

    box.fill("\n".join(f"line {n}" for n in range(12)))

    grown = box.bounding_box()
    column = page.get_by_role("complementary", name="Chat").bounding_box()
    assert grown is not None
    assert column is not None
    assert grown["height"] > start["height"]
    assert grown["height"] <= 0.4 * column["height"] + 1


PASTE = """([name, bytes]) => {
  const box = document.querySelector('textarea[aria-label="Message"]');
  const data = new DataTransfer();
  data.items.add(new File([new Uint8Array(bytes)], name, { type: "image/png" }));
  box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
}"""


# A16.12
@pytest.mark.e2e
def test_e2e_paste_file(page: Page, live_server: str) -> None:
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")
    expect(box).to_be_visible()

    page.evaluate(PASTE, ["shot.png", list(PNG)])
    expect(page.get_by_role("button", name="Remove shot.png")).to_be_visible()
    box.fill("echo-prompt")
    box.press("Enter")

    log = page.get_by_role("log", name="Chat messages")
    expect(log.get_by_text("shot.png", exact=True)).to_be_visible()
    expect(log).to_contain_text(f"{ATTACHMENTS}/")
    expect(page.get_by_role("button", name="Remove shot.png")).to_have_count(0)
