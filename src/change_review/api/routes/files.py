"""GET /api/files and /api/files/content: the files panel and one file (PLAN 6.4, M12)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from change_review.actions.files import FilesView, FileView, file_view, list_files
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


# Plain `def`s: they read files and may run git, so FastAPI runs them in a thread.
@router.get("/files", response_model=FilesView)
def get_files(deps: Annotated[AppDeps, Depends(get_deps)]) -> FilesView:
    return list_files(deps.context)


@router.get("/files/content", response_model=FileView)
def get_file(path: str, deps: Annotated[AppDeps, Depends(get_deps)]) -> FileView:
    return file_view(deps.context, path)
