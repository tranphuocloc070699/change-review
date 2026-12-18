"""GET, POST and DELETE /api/notes: the agent writes the notes of the shown change on demand (M29)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from change_review.actions.notes import NotesJob
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


@router.get("/notes", response_model=NotesJob)
def get_notes(deps: Annotated[AppDeps, Depends(get_deps)]) -> NotesJob:
    return deps.notes.view()


# 202: the job has started; it goes on in its own thread, and "notes-changed" events follow it.
@router.post("/notes", response_model=NotesJob, status_code=202)
def post_notes(deps: Annotated[AppDeps, Depends(get_deps)]) -> NotesJob:
    return deps.notes.start(deps.shown(), deps.events.publish)  # 409 when one runs


@router.delete("/notes", response_model=NotesJob)
def delete_notes(deps: Annotated[AppDeps, Depends(get_deps)]) -> NotesJob:
    return deps.notes.stop()
