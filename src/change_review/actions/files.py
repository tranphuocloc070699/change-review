"""The files panel (M12): the project's files with the ones this change touches marked, and one file as rows.

A file is "touched" when a step or a test of the review points at it. Its kind comes from the disk, not from the
review: "new" when the project has no such file yet, else "changed". The AI's folder is left out of the list: its
copies show inside the diffs.
"""

from typing import Literal

from pydantic import BaseModel

from change_review.actions.review_context import ReviewContext
from change_review.core.diff import DiffLine, full_diff, whole_file
from change_review.core.errors import FileNotShown
from change_review.core.models import Review
from change_review.core.paths import is_in_git_folder, is_inside

FileKind = Literal["new", "changed"]
TOO_BIG = 1_000_000  # bytes: a bigger file shows a note, not its lines


class FileEntry(BaseModel):
    path: str  # "src/app/maven.py"
    kind: FileKind | None  # None: not in this change
    step_id: str | None  # "maven"; None for a test file or an untouched one


class FilesView(BaseModel):
    files: list[FileEntry]  # sorted by path
    touched_count: int  # 4: "4 files in this change"


class FileView(BaseModel):
    path: str
    kind: FileKind | None
    step_id: str | None
    lines: list[DiffLine]  # a diff for a touched file, the whole file for another
    added: int  # "+" lines
    removed: int  # "-" lines
    note: str | None  # "Binary file: not shown." when there are no lines to show


def list_files(context: ReviewContext) -> FilesView:
    """The project's files, touched ones marked.

    Steps:
    1. The touched files and their steps, from the review.
    2. The project's files: git's list (without ignored files), or a walk when it is not a git repo.
    3. Join both: a touched file is listed even before it exists.
    """
    # step 1
    review = context.store.load(context.review_path).review
    touched = _touched(review)  # {"src/app/maven.py": "maven", "tests/test_maven.py": None}
    # step 2
    listed = context.git.listed_files(context.project)
    if listed is None:
        listed = context.workspace.walk_project()
    # step 3
    paths: set[str] = set(touched)
    for path in listed:
        if _shown(context, path):
            paths.add(path)
    files: list[FileEntry] = []
    for path in sorted(paths):
        files.append(FileEntry(path=path, kind=_kind(context, path, touched), step_id=touched.get(path)))
    return FilesView(files=files, touched_count=len(touched))


def file_view(context: ReviewContext, path: str) -> FileView:
    """One file as rows.

    Steps:
    1. Refuse a path outside the project, in .git or in the AI's folder (FileNotShown -> 404).
    2. A touched file: the file before the change (old) against the AI's copy (new). Another one: the whole file.
       "Before" is the last commit when git has the file (so after Accept the diff still shows what the change did);
       else the project's file as it is now.
    3. Not text, or too big: no rows, a note instead.
    """
    # step 1
    if not _shown(context, path):
        raise FileNotShown(f"No file {path} in the project.")
    review = context.store.load(context.review_path).review
    touched = _touched(review)
    workspace = context.workspace
    in_project = workspace.read_bytes(path, in_project_files=False)
    kind = _kind(context, path, touched)
    # step 2
    if kind is None:
        if in_project is None:
            raise FileNotShown(f"No file {path} in the project.")
        sides = [in_project]
    else:
        ai_copy = workspace.read_bytes(path, in_project_files=True)
        before = context.git.committed_text(context.project, path)  # None: no git, or a file not committed yet
        if before is None:
            before = in_project or b""
        sides = [before, ai_copy or b""]
    # step 3
    note = _why_not_shown(sides)
    lines: list[DiffLine] = []
    if note is None:
        texts = [side.decode("utf-8") for side in sides]
        lines = whole_file(texts[0]) if kind is None else full_diff(texts[0], texts[1])
    return FileView(
        path=path,
        kind=kind,
        step_id=touched.get(path),
        lines=lines,
        added=_count(lines, "+"),
        removed=_count(lines, "-"),
        note=note,
    )


def _touched(review: Review) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for test in review.tests:
        found[test.file] = None
    for step in review.steps:
        found[step.file] = step.id  # a step wins over a test on the same file
    return found


def _shown(context: ReviewContext, path: str) -> bool:
    """Inside the project, not in .git, not in the AI's folder."""
    if not is_inside(path):
        return False
    if is_in_git_folder(path):  # ".git/config", ".GIT/config"
        return False
    ai_dir = context.settings.ai_dir  # "docs/project-files"
    return path != ai_dir and not path.startswith(f"{ai_dir}/")


def _kind(context: ReviewContext, path: str, touched: dict[str, str | None]) -> FileKind | None:
    if path not in touched:
        return None
    if context.workspace.read_bytes(path, in_project_files=False) is None:
        return "new"
    return "changed"


def _why_not_shown(sides: list[bytes]) -> str | None:
    for side in sides:
        if len(side) > TOO_BIG:
            return "Over 1 MB: not shown."
        try:
            side.decode("utf-8")
        except UnicodeDecodeError:
            return "Binary file: not shown."
    return None


def _count(lines: list[DiffLine], sign: str) -> int:
    count = 0
    for line in lines:
        if line.sign == sign:
            count += 1
    return count
