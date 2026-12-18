"""M37 gate: show the test run as it goes, and say when no tests ran (PLAN section 7, M37).

The tools are fake shell scripts: a `cargo` or `pytest` on a PATH that holds only them and git, or a script set as
test_command. None of them is a real test tool.
"""

import dataclasses
import shutil
import stat
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.review_context import ReviewContext
from change_review.actions.run_tests import live_run, run_tests
from change_review.actions.sources import open_work
from helpers import login

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

CARGO_NONE = 'echo "running 0 tests"\necho "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured"\n'
CARGO_TWO = 'echo "running 2 tests"\necho "test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured"\n'
SLOW = 'echo "Compiling app"\n/bin/sleep 1\necho "1 passed"\n'


def _script(path: Path, body: str) -> Path:
    """A shell script at `path` that runs `body`. PATH may hold only fakes, so sleep is /bin/sleep."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def _bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tools: dict[str, str]) -> None:
    """PATH is only a folder with git and the fake `tools` ({"cargo": body}): nothing on this computer is found."""
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    git = shutil.which("git")
    assert git is not None
    (folder / "git").symlink_to(git)
    for name, body in tools.items():
        _script(folder / name, body)
    monkeypatch.setenv("PATH", str(folder))


def _found(project: Path, files: dict[str, str], tmp_path: Path) -> ReviewContext:
    """The sample's context with no test_command, reading the after side from a folder with only `files`."""
    after = tmp_path / "after"
    for path, text in files.items():
        (after / path).parent.mkdir(parents=True, exist_ok=True)
        (after / path).write_text(text)
    context = open_work(project).context
    settings = context.settings.model_copy(update={"test_command": None})
    return dataclasses.replace(context, settings=settings, after=after)


def _with_command(project: Path, command: list[str]) -> ReviewContext:
    context = open_work(project).context
    settings = context.settings.model_copy(update={"test_command": command})
    return dataclasses.replace(context, settings=settings)


@pytest.fixture
def slow_tool(project: Path, tmp_path: Path) -> Path:
    """test_command is a script that prints `Compiling app`, waits 1 s, then `1 passed`. Listed before `client`."""
    script = _script(tmp_path / "slow.sh", SLOW)
    (project / "change-review.toml").write_text(f'test_command = ["{script}"]\n')
    return script


# A37.1
def test_live_lines_while_running(slow_tool: Path, client: TestClient) -> None:
    login(client)
    posted = threading.Thread(target=client.post, args=["/api/run"])

    posted.start()
    live = _wait_for_line(client, "Compiling app")
    posted.join(timeout=10)

    assert live["started_at"] is not None
    last = client.get("/api/run/last").json()
    assert "Compiling app" in last["output"]
    assert "1 passed" in last["output"]


def _wait_for_line(client: TestClient, line: str) -> dict[str, object]:
    """GET /api/run/live until `line` is in it (5 s at most); the run is still going on then."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        live = client.get("/api/run/live").json()
        if line in live["lines"]:
            assert "1 passed" not in live["lines"], "the run ended before its live lines were read"
            return live
        time.sleep(0.05)
    pytest.fail(f"{line!r} never showed in GET /api/run/live")


# A37.2
def test_new_run_starts_with_no_lines(project: Path, tmp_path: Path) -> None:
    first = _script(tmp_path / "first.sh", 'echo "from the first run"\n')
    second = _script(tmp_path / "second.sh", 'echo "from the second run"\n')
    context = _with_command(project, [str(first)])
    run_tests(context)
    settings = context.settings.model_copy(update={"test_command": [str(second)]})
    context = dataclasses.replace(context, settings=settings)  # the same session: the same runs

    run_tests(context)

    assert live_run(context).lines == ["from the second run"]


# A37.3
def test_cargo_zero_tests_is_no_tests(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch, {"cargo": CARGO_NONE})
    context = _found(project, {"src-tauri/Cargo.toml": "[package]\n"}, tmp_path)

    result = run_tests(context)

    assert result.no_tests
    assert result.summary == "No tests found in src-tauri: cargo test ran, but there are no #[test] functions."
    assert result.exit_code == 0


# A37.4
def test_pytest_exit_5_is_no_tests(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch, {"pytest": 'echo "no tests ran in 0.01s"\nexit 5\n'})
    context = _found(project, {"pyproject.toml": "[project]\nname = 'app'\n"}, tmp_path)

    result = run_tests(context)

    assert result.no_tests
    assert result.summary == "No tests found in the project: pytest ran, but there are no test_*.py files."


# A37.5
def test_real_pass_is_not_no_tests(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch, {"cargo": CARGO_TWO})
    context = _found(project, {"Cargo.toml": "[package]\n"}, tmp_path)

    result = run_tests(context)

    assert not result.no_tests
    assert result.summary == "test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured"


@pytest.fixture
def cargo_project(project: Path) -> Path:
    """The sample with no test_command and a Cargo.toml at the top. Listed before `live_server`."""
    toml = project / "change-review.toml"
    lines = [line for line in toml.read_text().splitlines() if not line.startswith("test_command")]
    toml.write_text("\n".join(lines) + "\n")
    (project / "Cargo.toml").write_text("[package]\n")
    return project


def _run_from_menu(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Run tests").click()


# A37.6
@e2e
def test_e2e_live_lines_and_timer(
    cargo_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page: Page, live_server: str
) -> None:
    slow_cargo = 'echo "Compiling app"\n/bin/sleep 3\necho "test result: ok. 1 passed; 0 failed"\n'
    _bin(tmp_path, monkeypatch, {"cargo": slow_cargo})

    _run_from_menu(page, live_server)

    run = page.get_by_role("status", name="Test run")
    expect(run).to_contain_text("Running cargo test")
    expect(run).to_contain_text("0:0")
    expect(run.get_by_label("Latest output")).to_contain_text("Compiling app")
    expect(run).to_contain_text("1 passed", timeout=10_000)
    expect(run).not_to_contain_text("Running cargo test")


# A37.7
@e2e
def test_e2e_no_tests_not_green(
    cargo_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page: Page, live_server: str
) -> None:
    _bin(tmp_path, monkeypatch, {"cargo": CARGO_NONE})

    _run_from_menu(page, live_server)

    run = page.get_by_role("status", name="Test run")
    expect(run).to_contain_text("No tests found in the project: cargo test ran")
    run.get_by_role("button", name="Show output").click()
    expect(page.get_by_role("region", name="Test output")).to_contain_text("0 passed; 0 failed")
