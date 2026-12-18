"""What the routes need, made once in `create_app` and kept on `app.state.deps`.

Routes get it with `Depends(get_deps)`, so a test can build an app with any project and token. A route reads the
choice in use with `deps.shown()` (M28): the page may have picked one photo of the work.
"""

from dataclasses import dataclass, field

from fastapi import Request

from change_review.actions.events import EventHub
from change_review.actions.notes import NotesJobs
from change_review.actions.picks import Picks
from change_review.actions.review_context import ReviewContext


@dataclass
class AppDeps:
    context: ReviewContext  # what `open`, `commit` or `branch` made: the project, its settings, the source (M27)
    token: str  # "Xk3...": the secret in the link the CLI prints
    events: EventHub = field(default_factory=EventHub)  # one per server: the watcher publishes, pages subscribe
    picks: Picks = field(init=False)  # the change picker (M28)
    notes: NotesJobs = field(default_factory=NotesJobs)  # the agent writing notes on demand, one job at a time (M29)

    def __post_init__(self) -> None:
        self.picks = Picks(self.context)

    def shown(self) -> ReviewContext:
        """The context of the choice the page shows now: everything, one photo, or what is not checked yet."""
        return self.picks.current()


def get_deps(request: Request) -> AppDeps:
    return request.app.state.deps
