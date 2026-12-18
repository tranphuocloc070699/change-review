"""GET /api/picks and PUT /api/pick: the change picker under the title (M28)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from change_review.actions.picks import PicksView
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


class PickBody(BaseModel):
    id: str  # "005", "new", "all"


# Plain `def`s: they run git, so FastAPI runs them in a thread.
@router.get("/picks", response_model=PicksView)
def get_picks(deps: Annotated[AppDeps, Depends(get_deps)]) -> PicksView:
    return deps.picks.view()


@router.put("/pick", response_model=PicksView)
def put_pick(body: PickBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> PicksView:
    return deps.picks.pick(body.id)  # unknown -> 404
