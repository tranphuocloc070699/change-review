"""What the page shows (M27): the changed files git sees, the change's title, and the last test run.

`build_view` asks git again on every call, so a file an agent changes shows on the next request. The models here are
the API's answer: FastAPI turns them into the OpenAPI schema, and the page's types come from it (PLAN 2.6).
"""

from pydantic import BaseModel

from change_review.actions.files import count_rows, diff_rows
from change_review.actions.review_context import NotesKind, ReviewContext, load_change
from change_review.core.run_summary import RunResult
from change_review.core.source import FileKind, SourceKind


class FileCard(BaseModel):
    path: str  # "src/app/maven.py"
    kind: FileKind  # "new" | "changed" | "deleted"
    added: int  # 3: "+" lines
    removed: int  # 1: "-" lines


class ReviewView(BaseModel):
    source: SourceKind  # "work" | "commit" | "branch"
    label: str  # "Uncommitted changes since HEAD", "Commit 3f2a9c4: Add parser", "Branch origin/feature-x"
    change: str | None  # "005": the review file's number; None when the change has none
    title: str  # the review file's title, or the label
    review_file: str | None  # "docs/project-files/changes/005-parser.review.json"
    notes: NotesKind | None  # "file": the change's review file; "agent": written on demand (M29); None: no notes
    notes_stale: bool  # the agent's notes explain an older diff: the page offers to write them again (M29)
    files: list[FileCard]  # sorted by path; the review notes are not in it
    last_run: RunResult | None  # the last test run of this session, None before the first
    running: bool  # a test run is going on: the page shows "Running…" (M6)


def build_view(context: ReviewContext) -> ReviewView:
    """Steps:
    1. Ask git what changed, and load the change's review file.
    2. One card per file, with its "+3 -1" counts from the same rows the diff view shows.
    """
    # step 1
    change = load_change(context)
    # step 2
    cards: list[FileCard] = []
    for file in change.files:
        lines, _note = diff_rows(context, file.path, file.kind)
        cards.append(
            FileCard(path=file.path, kind=file.kind, added=count_rows(lines, "+"), removed=count_rows(lines, "-"))
        )
    return ReviewView(
        source=context.source.kind,
        label=context.source.label,
        change=change.number,
        title=change.title,
        review_file=change.review_file,
        notes=change.notes,
        notes_stale=change.notes_stale,
        files=cards,
        last_run=context.runs.last,
        running=context.runs.running,
    )
