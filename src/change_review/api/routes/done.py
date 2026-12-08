"""POST /api/done and POST /api/reopen: send the report to the terminal agent, or go back (PLAN 6.4, M7)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from change_review.actions.done import finish_review, reopen_review
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


class DoneAnswer(BaseModel):
    report: str  # the lines the terminal agent gets, ending in "waiting for your prompt"


@router.post("/done", response_model=DoneAnswer)
def post_done(deps: Annotated[AppDeps, Depends(get_deps)]) -> DoneAnswer:
    return DoneAnswer(report=finish_review(deps.context, deps.events.publish))


@router.post("/reopen", status_code=204)
def post_reopen(deps: Annotated[AppDeps, Depends(get_deps)]) -> Response:
    reopen_review(deps.context, deps.events.publish)
    return Response(status_code=204)
