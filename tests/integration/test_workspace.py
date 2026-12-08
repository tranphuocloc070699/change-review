"""Workspace: read the file in project-files, and compare it with the project's file."""

from pathlib import Path

import pytest

from change_review.adapters.workspace import Workspace
from change_review.settings import Settings
from helpers import make_project

pytestmark = pytest.mark.ai_generated

AI = "docs/project-files"


def test_step_state_missing(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{AI}/src/a.py": "x = 1\n"})

    state = Workspace(project, Settings()).step_state("src/a.py")

    assert state == "missing"


def test_step_state_same(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{AI}/src/a.py": "x = 1\n", "src/a.py": "x = 1\n"})

    state = Workspace(project, Settings()).step_state("src/a.py")

    assert state == "same"


def test_step_state_different(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{AI}/src/a.py": "x = 1\n", "src/a.py": "x = 2\n"})

    state = Workspace(project, Settings()).step_state("src/a.py")

    assert state == "different"


def test_step_state_no_copy_in_project_files(tmp_path: Path) -> None:
    project = make_project(tmp_path, {"src/a.py": "x = 2\n"})

    state = Workspace(project, Settings()).step_state("src/a.py")

    assert state == "different"


def test_read_from_project_files_uses_ai_dir(tmp_path: Path) -> None:
    project = make_project(tmp_path, {"ai/src/a.py": "x = 1\n"})

    code = Workspace(project, Settings(ai_dir="ai")).read_from_project_files("src/a.py")

    assert code == "x = 1\n"


def test_read_from_project_files_missing(tmp_path: Path) -> None:
    project = make_project(tmp_path, {})

    code = Workspace(project, Settings()).read_from_project_files("src/a.py")

    assert code is None


def test_walk_project_skips_tools_and_ai_folder(tmp_path: Path) -> None:
    project = make_project(
        tmp_path,
        {
            "src/app/base.py": "x = 1\n",
            ".env": "A=1\n",
            ".venv/lib/site.py": "",
            "web/node_modules/react/index.js": "",
            "src/app/__pycache__/base.cpython-312.pyc": "",
            "docs/project-files/src/app/base.py": "x = 2\n",
            "docs/pieces/README.md": "# goal\n",
        },
    )

    found = Workspace(project, Settings()).walk_project()

    assert found == [".env", "docs/pieces/README.md", "src/app/base.py"]
