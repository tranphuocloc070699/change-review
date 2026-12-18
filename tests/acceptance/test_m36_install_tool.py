"""M36 gate: help install the test tool from the page (PLAN section 7, M36).

No real install ever runs (PLAN 4.3): PATH is a folder of fake tools plus git, the folders installers use are one
empty folder of tmp_path (conftest's `no_install_folders`), and the page's terminal is the fake terminal, which
"installs" by writing a fake tool when it sees the end marker.
"""

import dataclasses
import shlex
import shutil
import stat
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from change_review.actions import test_setups
from change_review.actions.review_context import ReviewContext
from change_review.actions.run_tests import run_tests
from change_review.actions.sources import open_work

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

RUSTUP = "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"


def _bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *tools: str) -> Path:
    """PATH is only a folder with git and the fake `tools` in it: nothing installed on this computer is found."""
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    git = shutil.which("git")
    assert git is not None
    if not (folder / "git").exists():
        (folder / "git").symlink_to(git)
    for tool in tools:
        _fake_tool(folder / tool)
    monkeypatch.setenv("PATH", str(folder))
    return folder


def _fake_tool(script: Path) -> None:
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(f'#!/bin/sh\necho "{script.name} $* in $(pwd)"\necho "1 passed"\n')
    script.chmod(script.stat().st_mode | stat.S_IEXEC)


def _found(project: Path, files: dict[str, str], tmp_path: Path) -> ReviewContext:
    """The sample's context with no test_command, reading the after side from a folder with only `files`."""
    after = tmp_path / "after"
    after.mkdir()
    for path, text in files.items():
        (after / path).parent.mkdir(parents=True, exist_ok=True)
        (after / path).write_text(text)
    context = open_work(project).context
    settings = context.settings.model_copy(update={"test_command": None})
    return dataclasses.replace(context, settings=settings, after=after)


# A36.1
def test_missing_tool_offers_install(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch)
    context = _found(project, {"Cargo.toml": "[package]\n"}, tmp_path)

    result = run_tests(context)

    assert result.hint == "Rust tests need cargo. Install it: https://rustup.rs"
    [offer] = result.install
    assert offer.label == "Install cargo"
    assert offer.command == RUSTUP
    assert offer.folder == "~/.cargo/bin"
    assert offer.needs is None
    assert offer.changes is None


# A36.2
def test_nothing_found_offers_setups(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch, "uv")
    context = _found(project, {"app.py": "print(1)\n"}, tmp_path)

    result = run_tests(context)

    assert result.hint is not None
    assert result.hint.startswith("No test setup found.")
    [offer] = result.install
    assert offer.label == "Set up pytest"
    folder = shlex.quote(str((tmp_path / "after").resolve()))
    assert offer.command == f"(cd {folder} && uv init --bare && uv add --dev pytest)"
    assert offer.changes is not None
    assert "pyproject.toml" in offer.changes
    assert offer.needs is None


# A36.3
def test_brew_row_without_brew(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch)
    context = _found(project, {"go.mod": "module app\n"}, tmp_path)

    result = run_tests(context)

    [offer] = result.install
    assert offer.label == "Install go"
    assert offer.command is None
    assert offer.needs == "Homebrew is needed first: https://brew.sh"
    assert result.hint is not None
    assert "https://brew.sh" in result.hint


# A36.4
def test_tool_found_in_install_folder(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _bin(tmp_path, monkeypatch)
    home = tmp_path / "home"
    _fake_tool(home / ".cargo/bin/cargo")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(test_setups, "TOOL_FOLDERS", ("~/.cargo/bin",))
    context = _found(project, {"Cargo.toml": "[package]\n"}, tmp_path)

    result = run_tests(context)

    assert result.hint is None
    assert result.command == ["cargo", "test"]
    assert result.exit_code == 0, result.output
    assert "cargo test in" in result.output


@pytest.fixture
def cargo_project(project: Path) -> Path:
    """The sample with no test_command and a Cargo.toml at the top. Listed before `live_server`."""
    toml = project / "change-review.toml"
    lines = [line for line in toml.read_text().splitlines() if not line.startswith("test_command")]
    toml.write_text("\n".join(lines) + "\n")
    (project / "Cargo.toml").write_text("[package]\n")
    return project


def _open_hint(page: Page, live_server: str) -> Locator:
    page.goto(live_server)
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Run tests").click()
    run = page.get_by_role("status", name="Test run")
    expect(run).to_contain_text("Rust tests need cargo.")
    return run


# A36.5
@e2e
def test_e2e_install_dialog_then_terminal(
    cargo_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page: Page, live_server: str
) -> None:
    _bin(tmp_path, monkeypatch)
    run = _open_hint(page, live_server)

    run.get_by_role("button", name="Install cargo").click()
    dialog = page.get_by_role("dialog", name="Install cargo?")
    expect(dialog).to_contain_text(RUSTUP)
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_have_count(0)
    expect(page.get_by_role("region", name="Terminal")).to_have_count(0)

    run.get_by_role("button", name="Install cargo").click()
    page.get_by_role("dialog", name="Install cargo?").get_by_role("button", name="Install").click()

    terminal = page.get_by_role("region", name="Terminal")
    expect(terminal).to_contain_text("you said:")
    expect(terminal).to_contain_text("sh.rustup.rs")


# A36.6
@e2e
def test_e2e_tests_run_after_install(
    cargo_project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_install_folders: Path,
    page: Page,
    live_server: str,
) -> None:
    _bin(tmp_path, monkeypatch)
    monkeypatch.setenv("FAKE_INSTALL", str(no_install_folders / "cargo"))
    run = _open_hint(page, live_server)

    run.get_by_role("button", name="Install cargo").click()
    page.get_by_role("dialog", name="Install cargo?").get_by_role("button", name="Install").click()

    expect(page.get_by_role("region", name="Terminal")).to_contain_text("[change-review] exit 0")
    expect(run).to_contain_text("1 passed")
