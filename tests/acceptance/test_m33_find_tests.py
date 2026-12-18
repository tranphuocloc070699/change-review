"""M33 gate: Run tests finds the project's test command when change-review.toml has none (PLAN section 7, M33).

The tools (`npm`, `cargo`) are fake shell scripts in a folder of their own, and PATH is only that folder (plus git),
so a real `cargo` on this computer never runs and "not installed" can be tested (PLAN 4.3: nothing installed).
"""

import dataclasses
import os
import shutil
import stat
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from change_review.actions.review_context import ReviewContext
from change_review.actions.run_tests import run_tests
from change_review.actions.sources import open_work

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

PACKAGE = '{"scripts": {"test": "vitest run"}}'


def _bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *tools: str) -> Path:
    """A folder with fake `tools` that print where they ran and "1 passed"; PATH is only it, with git linked in."""
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    git = shutil.which("git")
    assert git is not None
    if not (folder / "git").exists():
        (folder / "git").symlink_to(git)
    for tool in tools:
        _fake_tool(folder, tool)
    monkeypatch.setenv("PATH", str(folder))
    return folder


def _fake_tool(folder: Path, tool: str) -> None:
    script = folder / tool
    script.write_text(f'#!/bin/sh\necho "{tool} $* in $(pwd)"\necho "1 passed"\n')
    script.chmod(script.stat().st_mode | stat.S_IEXEC)


def _found(project: Path, after: Path) -> ReviewContext:
    """The sample's context with no test_command set, reading the after side from `after`."""
    context = open_work(project).context
    settings = context.settings.model_copy(update={"test_command": None})
    return dataclasses.replace(context, settings=settings, after=after)


def _folder(tmp_path: Path, files: dict[str, str]) -> Path:
    after = tmp_path / "after"
    for path, text in files.items():
        (after / path).parent.mkdir(parents=True, exist_ok=True)
        (after / path).write_text(text)
    after.mkdir(exist_ok=True)
    return after


# A33.1
def test_runs_found_command_without_toml_setting(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    after = _folder(tmp_path, {"package.json": PACKAGE})
    _bin(tmp_path, monkeypatch, "npm")

    result = run_tests(_found(project, after))

    assert result.hint is None
    assert result.exit_code == 0, result.output
    assert result.command == ["npm", "test"]
    assert result.summary == "1 passed"


# A33.2
def test_finds_command_one_folder_down(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    after = _folder(tmp_path, {"src-tauri/Cargo.toml": "[package]\n", "README.md": "app\n"})
    _bin(tmp_path, monkeypatch, "cargo")

    result = run_tests(_found(project, after))

    assert result.command == ["cargo", "test"]
    assert result.folder == "src-tauri"
    assert f"in {(after / 'src-tauri').resolve()}" in result.output


# A33.3
def test_missing_tool_gives_install_hint(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    after = _folder(tmp_path, {"Cargo.toml": "[package]\n"})
    _bin(tmp_path, monkeypatch)

    result = run_tests(_found(project, after))

    assert result.hint == "Rust tests need cargo. Install it: https://rustup.rs"
    assert result.command == ["cargo", "test"]
    assert result.output == ""


# A33.4
def test_nothing_found_gives_setup_hint(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    after = _folder(tmp_path, {"README.md": "notes\n", "app.py": "print(1)\n"})
    _bin(tmp_path, monkeypatch)

    result = run_tests(_found(project, after))

    assert result.hint is not None
    assert result.hint.startswith("No test setup found. Add test_command to change-review.toml, or set up tests:")
    assert "Python → pytest" in result.hint
    assert result.command == []


# A33.6 (user, 2026-12-17: two setups found -> ask)
def test_two_setups_ask_then_remember(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    after = _folder(tmp_path, {"package.json": PACKAGE, "src-tauri/Cargo.toml": "[package]\n"})
    _bin(tmp_path, monkeypatch, "npm", "cargo")
    context = _found(project, after)

    asked = run_tests(context)
    picked = run_tests(context, folder="src-tauri")
    again = run_tests(context)

    assert asked.hint == "Two test setups found: pick the one to run."
    assert [(setup.folder, setup.command) for setup in asked.setups] == [
        (".", ["npm", "test"]),
        ("src-tauri", ["cargo", "test"]),
    ]
    assert asked.output == ""
    assert picked.command == ["cargo", "test"]
    assert picked.exit_code == 0
    assert again.command == ["cargo", "test"]  # remembered in .change-review/test-setup
    assert (project / ".change-review/test-setup").read_text().strip() == "src-tauri"


@pytest.fixture
def cargo_project(project: Path) -> Path:
    """The sample with no test_command and a Cargo.toml at the top. Listed before `live_server`."""
    toml = project / "change-review.toml"
    lines = [line for line in toml.read_text().splitlines() if not line.startswith("test_command")]
    toml.write_text("\n".join(lines) + "\n")
    (project / "Cargo.toml").write_text("[package]\n")
    return project


# A33.5
@e2e
def test_e2e_retry_after_hint(
    cargo_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page: Page, live_server: str
) -> None:
    tools = _bin(tmp_path, monkeypatch)
    page.goto(live_server)
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Run tests").click()
    run = page.get_by_role("status", name="Test run")
    expect(run).to_contain_text("Rust tests need cargo. Install it: https://rustup.rs")
    expect(run.get_by_role("link", name="https://rustup.rs")).to_be_visible()

    _fake_tool(tools, "cargo")
    run.get_by_role("button", name="Retry").click()

    expect(run).to_contain_text("1 passed")
    expect(run.get_by_role("button", name="Retry")).to_have_count(0)


# A33.7
@e2e
def test_e2e_pick_a_setup(
    cargo_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page: Page, live_server: str
) -> None:
    (cargo_project / "web").mkdir()
    (cargo_project / "web/package.json").write_text(PACKAGE)
    _bin(tmp_path, monkeypatch, "npm", "cargo")
    page.goto(live_server)
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Run tests").click()
    run = page.get_by_role("status", name="Test run")
    expect(run).to_contain_text("Two test setups found: pick the one to run.")

    run.get_by_role("button", name="npm test in web").click()

    expect(run).to_contain_text("1 passed")
    assert (cargo_project / ".change-review/test-setup").read_text().strip() == "web"
    assert os.environ["PATH"] == str(tmp_path / "bin")
