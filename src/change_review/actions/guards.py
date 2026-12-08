"""Checks every write does first, before it touches any file: is the change still current, and is the page's copy fresh?

Used by step actions (M4), test actions (M5) and the chat (M8). Doing them first means a refused click changes nothing.
"""

from change_review.actions.review_context import ReviewContext
from change_review.adapters.review_store import Loaded
from change_review.core.errors import OldChangeReadOnly, VersionConflict


def load_for_write(context: ReviewContext, expected_version: str) -> Loaded:
    """Load the review for a write, or refuse.

    Steps:
    1. Load the review file.
    2. A newer change exists -> OldChangeReadOnly (409): its files in project-files may hold the newer code (PLAN 2.3).
    3. The file is not the version the page loaded -> VersionConflict (409), before Accept copies anything.
    """
    # step 1
    loaded = context.store.load(context.review_path)
    # step 2
    check_not_old(context, loaded.review.change)
    # step 3
    if loaded.version != expected_version:
        name = context.review_path.name
        raise VersionConflict(f"{name} changed on disk since you loaded it. Reload and try again.")
    return loaded


def check_not_old(context: ReviewContext, change: str) -> None:
    newer = context.store.newer_change(change)  # "010" or None
    if newer is not None:
        raise OldChangeReadOnly(
            f"Change {change} is read-only: change {newer} is newer. Ask your agent for a new change to redo it."
        )
