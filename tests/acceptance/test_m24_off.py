"""M24 gate: `change-review off` undoes `init` (PLAN section 7, M24). Level 1 removes only the agent rules, so agents
edit files the normal way again; `--all` also deletes the settings and `.change-review/`, never docs/project-files/."""

import subprocess
import sys
from pathlib import Path

import pytest

from helpers import run_cli

pytestmark = pytest.mark.ai_generated

NOTES = "docs/project-files/changes"


def init(folder: Path) -> None:
    assert run_cli(folder, ["init"]).returncode == 0
    (folder / NOTES).mkdir(parents=True, exist_ok=True)  # init makes it
    (folder / NOTES / "004-a.review.json").write_text("X = 1\n")
    (folder / ".change-review/chat").mkdir(parents=True)


# A24.1
def test_off_removes_rules_keeps_data(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# Our rules\nUse tabs.\n")
    init(tmp_path)

    result = run_cli(tmp_path, ["off"])

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "AGENTS.md").read_text() == "# Our rules\nUse tabs.\n"
    assert not (tmp_path / "CHANGE_REVIEW.md").exists()
    assert not (tmp_path / ".claude").exists()
    assert not (tmp_path / "CLAUDE.md").exists()
    assert not (tmp_path / "GEMINI.md").exists()
    assert (tmp_path / "change-review.toml").is_file()
    assert (tmp_path / NOTES / "004-a.review.json").is_file()
    assert (tmp_path / ".change-review/chat").is_dir()
    assert "removed the change-review block from AGENTS.md" in result.stdout.splitlines()


# A24.2
def test_off_keeps_your_text_in_pointer_files(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("# Mine\n")
    init(tmp_path)

    run_cli(tmp_path, ["off"])

    assert (tmp_path / "CLAUDE.md").read_text() == "# Mine\n"
    assert not (tmp_path / "AGENTS.md").exists()  # it held only the block


# A24.3
def test_off_all(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("node_modules/\n")
    init(tmp_path)

    result = run_cli(tmp_path, ["off", "--all", "--yes"])

    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "change-review.toml").exists()
    assert not (tmp_path / ".change-review").exists()
    assert (tmp_path / ".gitignore").read_text() == "node_modules/\n"
    assert (tmp_path / NOTES / "004-a.review.json").is_file()
    assert f"kept {NOTES}/: it holds the review files, delete it yourself if you don't need them" in result.stdout


# A24.4
def test_off_all_asks_first(tmp_path: Path) -> None:
    init(tmp_path)

    result = subprocess.run(
        [sys.executable, "-m", "change_review", "off", "--all"],
        cwd=tmp_path,
        input="n\n",
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 1
    assert "Delete change-review.toml and .change-review/?" in result.stdout
    assert (tmp_path / "change-review.toml").is_file()
    assert (tmp_path / "AGENTS.md").is_file()  # a "no" changes nothing at all


# Found 2026-12-18: with no one to answer, `--all` crashed with an EOFError traceback.
def test_off_all_no_answer_changes_nothing(tmp_path: Path) -> None:
    init(tmp_path)

    result = subprocess.run(
        [sys.executable, "-m", "change_review", "off", "--all"],
        cwd=tmp_path,
        input="",  # the input ends before an answer
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert "No answer, so nothing changed. Add --yes" in result.stderr
    assert (tmp_path / "change-review.toml").is_file()
    assert (tmp_path / "AGENTS.md").is_file()


# A24.5
def test_off_twice(tmp_path: Path) -> None:
    init(tmp_path)
    run_cli(tmp_path, ["off"])

    result = run_cli(tmp_path, ["off"])

    assert result.returncode == 0
    assert result.stdout.splitlines() == ["change-review is already off here: nothing to remove."]
