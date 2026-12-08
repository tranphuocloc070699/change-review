"""The two copies of each file: the AI's version in project-files, and the real one in the project.

`read_from_project_files` gives the code the page shows, `step_state` compares the two copies, and `copy_to_project` is
what Accept does (M4). Paths come from review.json and were checked by the store on load.
"""

import hashlib
import shutil
from pathlib import Path
from typing import Literal

from change_review.settings import Settings

# Folders the files panel never walks into when the project is not a git repo (M12): tools and caches, not code.
SKIPPED_FOLDERS = {"node_modules", "__pycache__"}

# "missing": the project has no such file yet; "same": both copies are equal; "different": the project has another text.
State = Literal["missing", "same", "different"]


class Workspace:
    def __init__(self, project: Path, settings: Settings) -> None:
        self.project = project  # "/work/test-manager"
        self.settings = settings

    def project_files_path(self, relative_path: str) -> str:
        """Where the AI's copy of a file lives, as the user sees it: "docs/project-files/src/app/base.py"."""
        return f"{self.settings.ai_dir}/{relative_path}"

    def read_from_project_files(self, relative_path: str) -> str | None:
        """The AI's version of a file ("src/app/base.py"), or None when project-files has no such file."""
        path = self.project / self.project_files_path(relative_path)
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8", errors="replace")

    def step_state(self, relative_path: str) -> State:
        """Compare the project's file with the one in project-files.

        Steps:
        1. No file in the project -> "missing".
        2. Same bytes in both -> "same"; anything else (another text, or no copy in project-files) -> "different".
        """
        # step 1
        in_project = self.project / relative_path  # "/work/test-manager/src/app/base.py"
        if not in_project.is_file():
            return "missing"
        # step 2
        in_project_files = self.project / self.project_files_path(relative_path)
        if in_project_files.is_file() and in_project_files.read_bytes() == in_project.read_bytes():
            return "same"
        return "different"

    def copy_to_project(self, relative_path: str) -> None:
        """Copy the AI's file from project-files into the project, making its folders. Accept does this (piece 2).

        The caller checks first that the file in project-files exists.
        """
        source = self.project / self.project_files_path(relative_path)  # ".../docs/project-files/src/app/base.py"
        target = self.project / relative_path  # ".../src/app/base.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    def read_from_project(self, relative_path: str) -> str | None:
        """The project's own file ("tests/test_maven.py"), or None when the project has no such file."""
        path = self.project / relative_path
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8")

    def write_to_project(self, relative_path: str, text: str) -> None:
        """Write a project file, making its folders. Test Accept does this with the merged test file (piece 3)."""
        path = self.project / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def files_in_project_files(self) -> list[str]:
        """Every file the AI wrote in project-files, as project paths, without the notes folder: ["src/app/base.py"]."""
        root = self.project / self.settings.ai_dir
        notes = self.project / self.settings.notes_dir
        found: list[str] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.is_relative_to(notes) or "__pycache__" in path.parts:
                continue
            found.append(path.relative_to(root).as_posix())
        return found

    def fingerprints(self, relative_paths: list[str], in_project_files: bool) -> dict[str, str | None]:
        """A hash of each file, to see later what changed: {"src/app/maven.py": "9f86d0...", "src/app/new.py": None}.

        `in_project_files`: hash the AI's copies; else the project's own files. None = no such file.
        """
        found: dict[str, str | None] = {}
        for relative in relative_paths:
            path = self.project / (self.project_files_path(relative) if in_project_files else relative)
            found[relative] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        return found

    def existing(self, relative_paths: list[str]) -> list[str]:
        """The paths that are files in the project: the goal files the chat agent can read."""
        found: list[str] = []
        for relative in relative_paths:
            if (self.project / relative).is_file():
                found.append(relative)
        return found

    def walk_project(self) -> list[str]:
        """Every file of a project that is not a git repo, for the files panel (M12): ["src/app/maven.py", ...].

        Skips dot-folders (.git, .venv, .pytest_cache), SKIPPED_FOLDERS, and the AI's folder (its copies show as diffs).
        """
        ai_root = self.project / self.settings.ai_dir
        found: list[str] = []
        for path in sorted(self.project.rglob("*")):
            relative = path.relative_to(self.project)
            if not path.is_file() or path.is_relative_to(ai_root) or _skipped(relative.parts[:-1]):
                continue
            found.append(relative.as_posix())
        return found

    def read_bytes(self, relative_path: str, in_project_files: bool) -> bytes | None:
        """A file's bytes, the AI's copy or the project's own; None when there is no such file. The file view (M12)
        decodes it, so a binary file can be told apart."""
        path = self.project / (self.project_files_path(relative_path) if in_project_files else relative_path)
        if not path.is_file():
            return None
        return path.read_bytes()


def _skipped(folders: tuple[str, ...]) -> bool:
    for folder in folders:  # ("src", "app")
        if folder.startswith(".") or folder in SKIPPED_FOLDERS:
            return True
    return False
