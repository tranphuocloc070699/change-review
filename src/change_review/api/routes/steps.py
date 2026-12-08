"""POST /api/steps/{step_id}/{move}: a click on a step card (PLAN 6.4).

The page sends the version it loaded in `If-Match`; the answer is the new view, with the new version in `ETag`.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from change_review.actions.review_view import ReviewView
from change_review.actions.step_actions import move_step
from change_review.api.deps import AppDeps, get_deps
from change_review.api.versions import MoveBody, if_match
from change_review.core.status import Move

router = APIRouter()


# A plain `def`: Accept copies a file, so FastAPI runs it in a thread.
@router.post("/steps/{step_id}/{move}", response_model=ReviewView)
def post_step_move(
    step_id: str,
    move: Move,
    deps: Annotated[AppDeps, Depends(get_deps)],
    version: Annotated[str, Depends(if_match)],
    response: Response,
    body: MoveBody | None = None,
) -> ReviewView:
    reason = body.reason if body is not None else None
    view = move_step(deps.context, step_id, move, version, reason)
    response.headers["ETag"] = f'"{view.version}"'
    return view
