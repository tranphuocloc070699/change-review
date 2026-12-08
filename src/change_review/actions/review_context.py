"""Everything one review session needs, made once when `change-review open 004` starts.

Made here (not in the CLI or the API) because only actions may use the adapters (PLAN 2.1). The API keeps one
`ReviewContext` for the whole run and reads the review file again on every request.
"""

from dataclasses import dataclass, field
from pathlib import Path

from change_review.actions.done_state import DoneState
from change_review.actions.test_runs import TestRuns
from change_review.adapters.chat_agent import SubprocessChatAgent
from change_review.adapters.git_status import GitPorcelain
from change_review.adapters.pty_terminal import PtyTerminal
from change_review.adapters.review_store import ReviewStore, find_review
from change_review.adapters.test_runner import SubprocessTestRunner
from change_review.adapters.workspace import Workspace
from change_review.core.ports import ChatAgent, GitStatus, Terminal, TestRunner
from change_review.settings import Settings, load_settings


@dataclass(frozen=True)
class ReviewContext:
    project: Path  # "/work/test-manager", the folder `change-review open` runs in
    settings: Settings
    review_path: Path  # ".../docs/project-files/changes/004-maven-tests.review.json"
    store: ReviewStore
    workspace: Workspace
    runner: TestRunner = field(default_factory=SubprocessTestRunner)  # a test may pass a fake
    runs: TestRuns = field(default_factory=TestRuns)  # one run at a time (M6); the last result is in review.json
    done: DoneState = field(default_factory=DoneState)  # wait mode, and Done sent in this process (M7)
    chat_agent: ChatAgent = field(default_factory=SubprocessChatAgent)  # a test may pass a fake (M8)
    git: GitStatus = field(default_factory=GitPorcelain)  # the files panel's list (M12)
    terminal: Terminal = field(default_factory=PtyTerminal)  # `/terminal` (M13)


def open_review(project: Path, number: str) -> ReviewContext:
    """Find change `number` in the project and check that its review file loads.

    Steps:
    1. Read change-review.toml (or take the defaults).
    2. Find the review file: "4" -> "004-maven-tests.review.json".
    3. Load it once, so a broken file stops the CLI before a server starts.
    """
    # step 1
    settings = load_settings(project)
    # step 2
    review_path = find_review(project, settings, number)
    # step 3
    store = ReviewStore(project, settings)
    store.load(review_path)
    return ReviewContext(
        project=project,
        settings=settings,
        review_path=review_path,
        store=store,
        workspace=Workspace(project, settings),
    )
