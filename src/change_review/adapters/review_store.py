"""Find and load review files (PLAN 2.2, M27). Only the agent writes them; the page reads them on every request.

A review file is `NNN-short-name.review.json` in `notes_dir`. `check` finds one by its number; the page finds the one
its diff adds or changes (`core/source.py: review_file_of`) and loads it from the after side.
"""

from pathlib import Path

from pydantic import ValidationError

from change_review.core.errors import BadReview, ReviewNotFound, TwoReviews
from change_review.core.models import Review
from change_review.core.paths import is_in_git_folder, is_inside
from change_review.settings import Settings


def find_review(project: Path, settings: Settings, number: str) -> Path:
    """The review file of change `number` ("4" or "004").

    Steps:
    1. Pad the number to 3 digits: "4" -> "004".
    2. Look for "004-*.review.json" in the notes folder.
    3. None -> ReviewNotFound; two or more -> TwoReviews; one -> its path.
    """
    # step 1
    padded = number.zfill(3)  # "004"
    # step 2
    notes = project / settings.notes_dir  # ".../docs/project-files/changes"
    found = sorted(notes.glob(f"{padded}-*.review.json"))
    # step 3
    if not found:
        pattern = f"{padded}-*.review.json"
        raise ReviewNotFound(f"No review file for change {padded} in {settings.notes_dir} (looked for {pattern})")
    if len(found) > 1:
        names = ", ".join(path.name for path in found)
        raise TwoReviews(f"Two review files for change {padded}: {names}. Keep one.")
    return found[0]


def newest_review(project: Path, settings: Settings) -> Path:
    """The review file with the highest number in the notes folder (`check` with no number). None -> ReviewNotFound."""
    newest: Path | None = None
    for path in sorted((project / settings.notes_dir).glob("*.review.json")):
        if path.name.split("-", 1)[0].isdigit():
            newest = path  # sorted by name, so the last numbered one is the highest
    if newest is None:
        raise ReviewNotFound(f"No review file in {settings.notes_dir}")
    return newest


def load_review(path: Path) -> Review:
    """Read and check a review file.

    Steps:
    1. Read the bytes.
    2. Check the JSON against the Review model.
    3. Check that every file a question or a line note names stays inside the project, and out of its .git folder.
    """
    # step 1
    try:
        data = path.read_bytes()
    except FileNotFoundError as error:
        raise ReviewNotFound(f"No review file at {path}") from error
    # steps 2 and 3
    return load_review_text(data, path.name)


def load_review_text(data: bytes | str, file_name: str) -> Review:
    """Check a review's JSON: the Review model, then the paths it names (steps 2 and 3 of `load_review`). Also for a
    review read from git (a photo, M28) or printed by the agent (M29). `file_name` starts each error line."""
    # step 2
    try:
        review = Review.model_validate_json(data)
    except ValidationError as error:
        raise BadReview(f"{file_name}: {_first_problem(error)}") from error
    # step 3
    _check_paths(review, file_name)
    return review


def _first_problem(error: ValidationError) -> str:
    problem = error.errors()[0]
    where = ".".join(str(part) for part in problem["loc"])  # "questions.0.file", or "" for broken JSON
    if not where:
        return problem["msg"]  # "Invalid JSON: key must be a string at line 1 column 3"
    return f"{where}: {problem['msg']}"  # "questions.0.file: Field required"


def _check_paths(review: Review, file_name: str) -> None:
    """Every file a question or a line note names: inside the project, and not in git's own folder. Else BadReview."""
    for n, question in enumerate(review.questions, start=1):
        problem = _path_problem(question.file)
        if problem is not None:
            raise BadReview(f"{file_name}: question {n}: file '{question.file}' {problem}")
    for line_note in review.line_notes:
        problem = _path_problem(line_note.file)
        if problem is not None:
            raise BadReview(f"{file_name}: line note: file '{line_note.file}' {problem}")


def _path_problem(relative_path: str) -> str | None:
    """Why a path from review.json can't be used, as the end of the error line; None when it is fine."""
    if not is_inside(relative_path):  # "../secret.py"
        return "is outside the project"
    if is_in_git_folder(relative_path):  # ".git/config"
        return "is in the .git folder"
    return None
