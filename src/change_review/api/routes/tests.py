"""POST /api/tests/{name}/{move}: a click on a test card (PLAN 6.4).

Same as steps.py; the answer also has the notes of the merge ("make_pom is not in ...").
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from change_review.actions.test_actions import MoveTestAnswer, move_test
from change_review.api.deps import AppDeps, get_deps
from change_review.api.versions import MoveBody, if_match
from change_review.core.status import Move

router = APIRouter()


# A plain `def`: Accept writes a file, so FastAPI runs it in a thread.
@router.post("/tests/{name}/{move}", response_model=MoveTestAnswer)
def post_test_move(
    name: str,
    move: Move,
    deps: Annotated[AppDeps, Depends(get_deps)],
    version: Annotated[str, Depends(if_match)],
    response: Response,
    body: MoveBody | None = None,
) -> MoveTestAnswer:
    reason = body.reason if body is not None else None
    view = move_test(deps.context, name, move, version, reason)
    response.headers["ETag"] = f'"{view.version}"'
    return view
