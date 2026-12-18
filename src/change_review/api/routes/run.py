"""POST /api/run, GET /api/run/last and GET /api/run/live: run the project's tests from the ⋮ menu (PLAN 6.4, piece 4),
and see the run as it goes (M37)."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel

from change_review.actions.run_tests import last_run, live_run, run_tests
from change_review.api.deps import AppDeps, get_deps
from change_review.core.run_summary import RunLive, RunResult

router = APIRouter()


class RunRequest(BaseModel):
    folder: str | None = None  # "src-tauri": the test setup picked on the page (M33); None: as before


# A plain `def`: the run takes seconds to minutes, so FastAPI runs it in a thread and the page stays live.
@router.post("/run", response_model=RunResult)
def post_run(
    deps: Annotated[AppDeps, Depends(get_deps)], body: Annotated[RunRequest | None, Body()] = None
) -> RunResult:
    return run_tests(deps.shown(), deps.events.publish, body.folder if body is not None else None)


@router.get("/run/last", response_model=RunResult | None)
def get_last_run(deps: Annotated[AppDeps, Depends(get_deps)]) -> RunResult | None:
    return last_run(deps.shown())


# The page asks again each time it hears "run-output" (M37); the event carries no data (PLAN 2.4).
@router.get("/run/live", response_model=RunLive)
def get_live_run(deps: Annotated[AppDeps, Depends(get_deps)]) -> RunLive:
    return live_run(deps.shown())
