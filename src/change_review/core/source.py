"""What one review page shows (M27): a diff between two sides that git knows, and which files of it are shown.

Pure: `adapters/git_repo.py` asks git for the changed files, `actions/sources.py` makes the `DiffSource`, and the
functions here pick what the page shows from them. Three sources: your uncommitted work, one commit, a branch;
your work can also be split into its photos (M28).
"""

import re
from dataclasses import dataclass
from typing import Literal

SourceKind = Literal["work", "photo", "commit", "branch"]  # "photo": one checked change of your work (M28)
FileKind = Literal["new", "changed", "deleted"]

REVIEW_SUFFIX = ".review.json"


@dataclass(frozen=True)
class DiffSource:
    kind: SourceKind
    base: str  # the "before" side, a git rev: "HEAD", or a commit id ("3f2a9c4..." for a parent or a merge-base)
    head: str | None  # the "after" side's commit id (a commit, a branch, a photo); None = the files on disk
    label: str  # "Uncommitted changes since HEAD": the page's title when the change has no review file
    name: str  # "work", "commit-3f2a9c4", "branch-origin-feature-x": keeps each source's state (answers, chat) apart


@dataclass(frozen=True)
class ChangedFile:
    path: str  # "src/app/maven.py", from the project folder; a rename is "changed" on its new path
    kind: FileKind


def shown_files(changed: list[ChangedFile], notes_dir: str) -> list[ChangedFile]:
    """The changed files the page shows as cards: all but the review notes (`notes_dir`), sorted by path."""
    shown: list[ChangedFile] = []
    for file in changed:
        if not _in_folder(file.path, notes_dir):
            shown.append(file)
    return sorted(shown, key=_by_path)


def review_file_of(changed: list[ChangedFile], notes_dir: str) -> str | None:
    """The review file that holds this change's notes: the one the diff adds or changes, the highest number first.

    "docs/project-files/changes/005-parser.review.json", or None when the change has none (an agent that wrote no
    notes, a coworker's plain commit).
    """
    found = review_files_of(changed, notes_dir)
    return found[0] if found else None


def review_files_of(changed: list[ChangedFile], notes_dir: str) -> list[str]:
    """Every review file the diff adds or changes, the highest number first (M40): a commit can hold several changes,
    ["docs/project-files/changes/005-parser.review.json", "docs/project-files/changes/004-tests.review.json"]."""
    found: list[str] = []
    for file in changed:
        name = file.path.rsplit("/", 1)[-1]  # "005-parser.review.json"
        if file.kind == "deleted" or not name.endswith(REVIEW_SUFFIX):
            continue
        if _in_folder(file.path, notes_dir) and name.split("-", 1)[0].isdigit():
            found.append(file.path)
    return sorted(found, key=_number_of, reverse=True)


def slug(ref: str) -> str:
    """A folder name for a ref: "origin/feature-x" -> "origin-feature-x"."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", ref).strip("-.") or "ref"


def _in_folder(path: str, folder: str) -> bool:
    folder = folder.strip("/")  # "docs/project-files/changes"
    return path == folder or path.startswith(f"{folder}/")


def _number_of(path: str) -> int:
    name = path.rsplit("/", 1)[-1]
    return int(name.split("-", 1)[0])  # "005-parser.review.json" -> 5


def _by_path(file: ChangedFile) -> str:
    return file.path
