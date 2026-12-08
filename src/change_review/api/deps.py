"""What the routes need, made once in `create_app` and kept on `app.state.deps`.

Routes get it with `Depends(get_deps)`, so a test can build an app with any project and token.
"""

from dataclasses import dataclass, field

from fastapi import Request

from change_review.actions.events import EventHub
from change_review.actions.review_context import ReviewContext


@dataclass(frozen=True)
class AppDeps:
    context: ReviewContext  # the project, its settings, the review file, the store
    token: str  # "Xk3...": the secret in the link the CLI prints
    events: EventHub = field(default_factory=EventHub)  # one per server: the watcher publishes, pages subscribe


def get_deps(request: Request) -> AppDeps:
    return request.app.state.deps
