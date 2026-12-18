"""GET /api/changes: the last 10 files that changed outside the page, newest first (M26).

The live channel sends each burst as `files-changed`; this route is for a page that (re)loads and missed them.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from change_review.actions.events import ChangesView
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


@router.get("/changes", response_model=ChangesView)
def get_changes(deps: Annotated[AppDeps, Depends(get_deps)]) -> ChangesView:
    return deps.events.recent()
