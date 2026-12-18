"""GET /api/map (M18): the changed files as boxes, and which imports which as arrows.

The boxes are the change's files that still exist (M27: from git); the arrows come from their text on the after side
(`core/imports.py`).
"""

from typing import Literal

from pydantic import BaseModel

from change_review.actions.review_context import ReviewContext, load_change
from change_review.core.imports import Arrow, broken_files, find_arrows


class MapFile(BaseModel):
    path: str  # "src/app/maven.py"
    kind: Literal["new", "changed"]
    note: str | None  # "could not read its imports (line 3)"


class FileMap(BaseModel):
    files: list[MapFile]  # sorted by path; a deleted file has no box
    arrows: list[Arrow]


def file_map(context: ReviewContext) -> FileMap:
    """Steps:
    1. The boxes: each changed file that is not deleted.
    2. Read each one on the after side.
    3. The arrows between them, and a note on a file that doesn't parse.
    """
    # step 1
    boxes: list[MapFile] = []
    for file in load_change(context).files:
        if file.kind != "deleted":
            boxes.append(MapFile(path=file.path, kind=file.kind, note=None))
    # step 2
    texts: dict[str, str] = {}
    for box in boxes:
        path = context.after_path(box.path)
        if path.is_file():
            texts[box.path] = path.read_text(encoding="utf-8", errors="replace")
    # step 3
    broken = broken_files(texts)  # {"src/app/__init__.py": 3}
    for box in boxes:
        if box.path in broken:
            box.note = f"could not read its imports (line {broken[box.path]})"
    return FileMap(files=boxes, arrows=find_arrows(texts))
