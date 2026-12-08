"""GET /api/review: the whole review as the page shows it (PLAN 6.4)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from change_review.actions.review_view import ReviewView, build_view
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


# A plain `def`: it reads files, so FastAPI runs it in a thread and the server stays free meanwhile.
@router.get("/review", response_model=ReviewView)
def get_review(deps: Annotated[AppDeps, Depends(get_deps)], response: Response) -> ReviewView:
    view = build_view(deps.context)
    # The version again as the ETag: an ETag is a quoted string (RFC 9110 8.8.3). M4's writes send it back in If-Match.
    response.headers["ETag"] = f'"{view.version}"'
    return view
