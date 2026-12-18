"""M22 gate: every agent sees the rules (PLAN section 7, M22). `AGENTS.md` keeps them; CLAUDE.md and GEMINI.md import
it with `@AGENTS.md`, because Claude Code and Gemini CLI don't read AGENTS.md on their own."""

from pathlib import Path

import pytest

from helpers import run_cli

pytestmark = pytest.mark.ai_generated


# A22.1
def test_init_writes_pointer_files(tmp_path: Path) -> None:
    result = run_cli(tmp_path, ["init"])

    assert result.returncode == 0
    assert (tmp_path / "CLAUDE.md").read_text() == "@AGENTS.md\n"
    assert (tmp_path / "GEMINI.md").read_text() == "@AGENTS.md\n"
    assert "CLAUDE.md imports AGENTS.md" in result.stdout


# A22.2
def test_init_keeps_own_pointer_text(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("# My rules\nUse tabs.")
    (tmp_path / "GEMINI.md").write_text("@AGENTS.md\nmore\n")

    run_cli(tmp_path, ["init"])
    run_cli(tmp_path, ["init"])

    assert (tmp_path / "CLAUDE.md").read_text() == "# My rules\nUse tabs.\n\n@AGENTS.md\n"
    assert (tmp_path / "GEMINI.md").read_text() == "@AGENTS.md\nmore\n"


# A22.3
def test_init_long_rules_in_own_file(tmp_path: Path) -> None:
    (tmp_path / "CHANGE_REVIEW.md").write_text("my stale copy\n")

    run_cli(tmp_path, ["init"])

    agents = (tmp_path / "AGENTS.md").read_text()
    rules = (tmp_path / "CHANGE_REVIEW.md").read_text()
    assert "@CHANGE_REVIEW.md" in agents
    assert "at most 8 questions" not in agents  # M31: the question rules (was "never more than 10")
    assert "at most 8 questions" in rules
    assert "my stale copy" not in rules
    assert len(agents.splitlines()) < 20
