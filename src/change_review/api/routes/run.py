"""POST /api/run and GET /api/run/last: run the project's tests from the ⋮ menu (PLAN 6.4, piece 4)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from change_review.actions.run_tests import last_run, run_tests
from change_review.api.deps import AppDeps, get_deps
from change_review.core.run_summary import RunResult

router = APIRouter()


# A plain `def`: the run takes seconds to minutes, so FastAPI runs it in a thread and the page stays live.
@router.post("/run", response_model=RunResult)
def post_run(deps: Annotated[AppDeps, Depends(get_deps)]) -> RunResult:
    return run_tests(deps.context, deps.events.publish)


@router.get("/run/last", response_model=RunResult | None)
def get_last_run(deps: Annotated[AppDeps, Depends(get_deps)]) -> RunResult | None:
    return last_run(deps.context)
