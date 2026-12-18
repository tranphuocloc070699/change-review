"""GET /api/review: the whole review as the page shows it (PLAN 6.4)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from change_review.actions.review_view import ReviewView, build_view
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


# A plain `def`: it runs git and reads files, so FastAPI runs it in a thread and the server stays free meanwhile.
@router.get("/review", response_model=ReviewView)
def get_review(deps: Annotated[AppDeps, Depends(get_deps)]) -> ReviewView:
    return build_view(deps.shown())
