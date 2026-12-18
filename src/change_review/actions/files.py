"""The files panel (M12): the after side's files with the changed ones marked, and one file as rows (M27: from git).

A changed file shows as a diff: the file at `base` against the after side (your disk, or the worktree). Any other file
shows whole, as the after side has it. `.git` and `.change-review` (the worktrees, the chat) are never shown.
"""

from pydantic import BaseModel

from change_review.actions.review_context import Change, ReviewContext, load_change
from change_review.core.diff import DiffLine, full_diff, whole_file
from change_review.core.errors import FileNotShown
from change_review.core.paths import is_in_git_folder, is_inside
from change_review.core.source import FileKind

TOO_BIG = 1_000_000  # bytes: a bigger file shows a note, not its lines
STATE = ".change-review"


class FileEntry(BaseModel):
    path: str  # "src/app/maven.py"
    kind: FileKind | None  # None: not in this change


class FilesView(BaseModel):
    files: list[FileEntry]  # sorted by path
    touched_count: int  # 4: "4 files in this change"


class LineNoteView(BaseModel):
    line: int  # 13: a line of the after side, the row whose `new` number it is
    note: str  # "**.stem** is the file name without its last suffix"


class FileView(BaseModel):
    path: str
    kind: FileKind | None
    lines: list[DiffLine]  # a diff for a changed file, the whole file for another
    added: int  # "+" lines
    removed: int  # "-" lines
    note: str | None  # "Binary file: not shown." when there are no lines to show
    line_notes: list[LineNoteView]  # "Explain lines" (M18): sorted by line; [] for a file not in the change


def list_files(context: ReviewContext) -> FilesView:
    """The after side's files, changed ones marked; a deleted file is listed too, so you can open its diff.

    Steps:
    1. The changed files, from git.
    2. Every file git would show in the after side (no ignored files).
    3. Join both.
    """
    # step 1
    change = load_change(context)
    # step 2
    paths: set[str] = set()
    for path in context.git.listed_files(context.after):
        if _shown(path):
            paths.add(path)
    # step 3
    for file in change.files:
        paths.add(file.path)
    files = [FileEntry(path=path, kind=_kind(change, path)) for path in sorted(paths)]
    return FilesView(files=files, touched_count=len(change.files))


def file_view(context: ReviewContext, path: str) -> FileView:
    """One file as rows, and its line notes.

    Steps:
    1. Refuse a path outside the project, in .git or in .change-review (FileNotShown -> 404).
    2. The rows: a diff for a changed file, the whole file for another; none of it -> 404.
    """
    # step 1
    if not _shown(path):
        raise FileNotShown(f"No file {path} in the project.")
    change = load_change(context)
    kind = _kind(change, path)
    # step 2
    if kind is None and not context.after_path(path).is_file():
        raise FileNotShown(f"No file {path} in the project.")
    lines, note = diff_rows(context, path, kind)
    return FileView(
        path=path,
        kind=kind,
        lines=lines,
        added=count_rows(lines, "+"),
        removed=count_rows(lines, "-"),
        note=note,
        line_notes=_line_notes(change, path) if kind is not None else [],
    )


def diff_rows(context: ReviewContext, path: str, kind: FileKind | None) -> tuple[list[DiffLine], str | None]:
    """The rows of one file, and a note instead of rows when it isn't text or is too big.

    Steps:
    1. The two sides: before = the file at `base` (none for a new file), after = the after side (none when deleted).
       A file not in the change has one side: the after side, shown whole.
    2. Not text, or too big: no rows, a note instead.
    """
    # step 1
    after = _read(context, path) if kind != "deleted" else b""
    if kind is None:
        sides = [after or b""]
    else:
        before = context.git.show(context.source.base, path) if kind != "new" else b""
        sides = [before or b"", after or b""]
    # step 2
    note = _why_not_shown(sides)
    if note is not None:
        return [], note
    texts = [side.decode("utf-8") for side in sides]
    lines = whole_file(texts[0]) if kind is None else full_diff(texts[0], texts[1])
    return lines, None


def count_rows(lines: list[DiffLine], sign: str) -> int:
    count = 0
    for line in lines:
        if line.sign == sign:
            count += 1
    return count


def _kind(change: Change, path: str) -> FileKind | None:
    for file in change.files:
        if file.path == path:
            return file.kind
    return None


def _read(context: ReviewContext, path: str) -> bytes | None:
    file = context.after_path(path)
    if not file.is_file():
        return None
    return file.read_bytes()


def _line_notes(change: Change, path: str) -> list[LineNoteView]:
    if change.review is None:
        return []
    notes: list[LineNoteView] = []
    for line_note in change.review.line_notes:
        if line_note.file == path:
            notes.append(LineNoteView(line=line_note.line, note=line_note.note))
    return sorted(notes, key=_by_line)


def _by_line(note: LineNoteView) -> int:
    return note.line


def _shown(path: str) -> bool:
    """Inside the project, not in .git, not in .change-review (the worktrees and the chat live there)."""
    if not is_inside(path):
        return False
    if is_in_git_folder(path):  # ".git/config", ".GIT/config"
        return False
    return path != STATE and not path.startswith(f"{STATE}/")


def _why_not_shown(sides: list[bytes]) -> str | None:
    for side in sides:
        if len(side) > TOO_BIG:
            return "Over 1 MB: not shown."
        try:
            side.decode("utf-8")
        except UnicodeDecodeError:
            return "Binary file: not shown."
    return None
