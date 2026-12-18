"""Our own folder never gets into a photo, nor into `git status`, even in a project whose .gitignore doesn't list it
(M28): `.change-review/.gitignore` with `*` is the one rule every project gets."""

from pathlib import Path

import pytest

from helpers import git, run_cli

pytestmark = pytest.mark.ai_generated


def test_state_folder_kept_out_without_project_gitignore(project: Path) -> None:
    gitignore = project / ".gitignore"
    gitignore.write_text(gitignore.read_text().replace(".change-review/\n", ""))
    (project / ".change-review").mkdir(exist_ok=True)
    (project / ".change-review/.gitignore").unlink(missing_ok=True)
    (project / ".change-review/chat.json").write_text("{}")

    done = run_cli(project, ["check", "004"])

    assert done.returncode == 0, done.stdout + done.stderr
    files = git(project, "ls-tree", "-r", "--name-only", "refs/change-review/004").split()
    assert [path for path in files if path.startswith(".change-review")] == []
    assert ".change-review" not in git(project, "status", "--porcelain")
