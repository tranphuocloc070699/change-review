"""Everything one review session needs, made once when `change-review open`, `commit` or `branch` starts (M27).

Made here (not in the CLI or the API) because only actions may use the adapters (PLAN 2.1). The API keeps one
`ReviewContext` for the whole run and asks git again on every request (`load_change`), so what an agent changes
shows on the next one.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from change_review.actions.test_runs import TestRuns
from change_review.adapters.chat_agent import AnyChatAgent
from change_review.adapters.git_repo import NOW_INDEX, GitRepo
from change_review.adapters.pty_terminal import PtyTerminal
from change_review.adapters.review_store import load_review
from change_review.adapters.test_runner import SubprocessTestRunner
from change_review.core.models import Review
from change_review.core.ports import ChatAgent, Terminal, TestRunner
from change_review.core.source import ChangedFile, DiffSource, review_file_of, shown_files
from change_review.settings import Settings

AGENT_NOTES = ".change-review/notes"  # the notes the agent wrote on demand (M29), one file per choice
NotesKind = Literal["file", "agent"]  # "file": a review file in the diff; "agent": written on demand (M29)


@dataclass(frozen=True)
class ReviewContext:
    project: Path  # "/work/test-manager", the folder the command runs in
    settings: Settings
    source: DiffSource  # what is compared: your work, a commit, a branch
    after: Path  # where the after side's files are: the project, or a worktree ".../.change-review/worktrees/x"
    git: GitRepo
    runner: TestRunner = field(default_factory=SubprocessTestRunner)  # a test may pass a fake
    runs: TestRuns = field(default_factory=TestRuns)  # one run at a time (M6), and the last result
    chat_agent: ChatAgent = field(default_factory=AnyChatAgent)  # a test may pass a fake (M8)
    terminal: Terminal = field(default_factory=PtyTerminal)  # `/terminal` (M13)
    choice: str = "all"  # which choice of the picker this is (M28): "all", "new", "photo-005", "009" (M40)
    review_file: str | None = None  # the review picked in a commit with several (M40); None: the highest number

    def state_key(self, change: str | None) -> str:
        """The name a change's own state is kept under (answers, chat): "work-005"; "branch-origin-x-000" (M21)."""
        return f"{self.source.name}-{change or '000'}"

    def after_path(self, relative_path: str) -> Path:
        """A file of the after side on disk: "src/app.py" -> ".../src/app.py" or ".../worktrees/x/src/app.py"."""
        return self.after / relative_path


@dataclass(frozen=True)
class Change:
    """What the page shows right now: the changed files, and the review file the change brought, if any."""

    files: list[ChangedFile]  # without the review notes, sorted by path
    review: Review | None  # None: the change has no notes
    review_file: str | None  # "docs/project-files/changes/005-parser.review.json", ".change-review/notes/work-all..."
    title: str  # the review's title, or the source's label
    notes: NotesKind | None = None  # where the notes come from; None: there are none
    notes_stale: bool = False  # the agent's notes explain an older diff than this one (M29)

    @property
    def number(self) -> str | None:
        """ "005", or None without a review file in the diff (no notes, or the agent's notes on demand)."""
        return None if self.review is None or self.notes != "file" else self.review.change


def load_change(context: ReviewContext) -> Change:
    """Ask git what changed, and load the review file the change adds or edits.

    Steps:
    1. The changed files from base to the after side.
    2. Split them: the review file (the picked one, or the highest number) and the files the page shows.
    3. Load the review from the after side; a broken one stops here (BadReview -> 422), so the agent sees why.
    4. No review file in the diff: the notes the agent wrote on demand for this choice, if any (M29); their `for`
       says whether they explain this diff or an older one.
    """
    # step 1
    source = context.source
    changed = context.git.changed_files(source.base, source.head)
    # step 2
    notes_dir = context.settings.notes_dir
    review_file = context.review_file or review_file_of(changed, notes_dir)
    files = shown_files(changed, notes_dir)
    # step 3
    if review_file is not None:
        review = load_review(context.after_path(review_file))
        return Change(files=files, review=review, review_file=review_file, title=review.title, notes="file")
    # step 4
    path = agent_notes_path(context)
    if not path.is_file():
        return Change(files=files, review=None, review_file=None, title=source.label)
    review = load_review(path)
    explains = (review.model_extra or {}).get("for")  # "a1b2c3d...e78d10b..."
    return Change(
        files=files,
        review=review,
        review_file=path.relative_to(context.project).as_posix(),
        title=review.title,
        notes="agent",
        notes_stale=explains != explained(context),
    )


def agent_notes_path(context: ReviewContext) -> Path:
    """Where the agent's notes of this choice are kept (M29): ".../.change-review/notes/work-all.review.json",
    "commit-3f2a9c4.review.json", "work-photo-005.review.json"."""
    key = context.source.name  # "commit-3f2a9c4", "branch-origin-x"
    if context.source.kind in ("work", "photo"):
        key = f"{key}-{context.choice}"  # "work-all", "work-new", "work-photo-005"
    return context.project / AGENT_NOTES / f"{key}.review.json"


def explained(context: ReviewContext) -> str:
    """What a choice compares, as ids: "<base>..<after tree>" (M29). The folder's tree changes with every edit, a
    commit's never: notes keep it in `for`, so the page can tell they are older than the diff."""
    git = context.git
    source = context.source
    after = git.folder_tree(NOW_INDEX) if source.head is None else git.tree_of(source.head)
    return f"{git.id_of(source.base)}..{after}"
