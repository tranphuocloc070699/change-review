"""Find, load and save review files. The only code that writes a review.json (PLAN 2.2).

Two agents also write these files from outside the server, so every save checks that the file is still the one you
loaded (the version), and writes the new file in one step (atomic), so a crash never leaves half a file.
"""

import hashlib
import os
import threading
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from change_review.core.errors import BadReview, ReviewNotFound, TwoReviews, VersionConflict
from change_review.core.models import Review
from change_review.core.paths import is_in_git_folder, is_inside
from change_review.settings import Settings

# One lock for every save in this process: check the version and write, with no other save in between.
_SAVE_LOCK = threading.Lock()


@dataclass(frozen=True)
class Loaded:
    review: Review
    version: str  # "3f2a9c41d07be815": who saves must send it back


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


class ReviewStore:
    def __init__(self, project: Path, settings: Settings) -> None:
        self.project = project
        self.settings = settings

    def load(self, path: Path) -> Loaded:
        """Read and check a review file.

        Steps:
        1. Read the bytes; the version is their hash.
        2. Check the JSON against the Review model.
        3. Check that every file path stays inside the project, and out of its .git folder.
        """
        # step 1
        try:
            data = path.read_bytes()
        except FileNotFoundError as error:
            raise ReviewNotFound(f"No review file at {path}") from error
        # step 2
        try:
            review = Review.model_validate_json(data)
        except ValidationError as error:
            raise BadReview(f"{path.name}: {_first_problem(error)}") from error
        # step 3
        _check_paths(review, path.name)
        return Loaded(review=review, version=_version(data))

    def save(self, path: Path, review: Review, expected_version: str) -> str:
        """Write the review if the file is still the version you loaded. Returns the new version.

        Steps:
        1. Under the lock, read the file again and compare its version with the one you loaded.
        2. Write the new text into "<name>.tmp" next to it, and push it to the disk (fsync).
        3. Swap the tmp file in with os.replace: one step, so readers see the old file or the new one, never half.
        """
        data = (review.model_dump_json(indent=2) + "\n").encode()
        tmp = path.with_name(path.name + ".tmp")  # "004-maven-tests.review.json.tmp"
        with _SAVE_LOCK:
            # step 1
            current = _version(path.read_bytes())
            if current != expected_version:
                raise VersionConflict(f"{path.name} changed on disk since you loaded it. Reload and try again.")
            # step 2
            try:
                with tmp.open("wb") as file:
                    file.write(data)
                    file.flush()
                    os.fsync(file.fileno())
                # step 3
                os.replace(tmp, path)  # noqa: PTH105 (PLAN 2.2 names os.replace; test A1.11 patches it)
            finally:
                tmp.unlink(missing_ok=True)  # after a good replace the tmp is gone; after a failure, clean it up
        return _version(data)

    def review_files(self) -> list[Path]:
        """Every review file in the notes folder: [".../004-maven-tests.review.json", ".../010-later.review.json"]."""
        notes = self.project / self.settings.notes_dir
        return sorted(notes.glob("*.review.json"))

    def newer_change(self, number: str) -> str | None:
        """The highest change number above `number` in the notes folder ("010"), or None when this change is the newest.

        A change with a newer one is read-only (PLAN 2.3): its files in project-files may already hold the newer code.
        """
        newest: str | None = None
        for path in self.review_files():
            other = path.name.split("-", 1)[0]  # "010-later.review.json" -> "010"
            if not other.isdigit():
                continue
            if int(other) <= int(number):
                continue
            if newest is None or int(other) > int(newest):
                newest = other
        return newest


def _version(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]  # "3f2a9c41d07be815"


def _first_problem(error: ValidationError) -> str:
    problem = error.errors()[0]
    where = ".".join(str(part) for part in problem["loc"])  # "steps.0.file", or "" for broken JSON
    if not where:
        return problem["msg"]  # "Invalid JSON: key must be a string at line 1 column 3"
    return f"{where}: {problem['msg']}"  # "steps.0.file: Field required"


def _check_paths(review: Review, file_name: str) -> None:
    """Every file a step or a test names: inside the project, and not in git's own folder. Else BadReview."""
    for step in review.steps:
        problem = _path_problem(step.file)
        if problem is not None:
            raise BadReview(f"{file_name}: step '{step.id}': file '{step.file}' {problem}")
    for test in review.tests:
        problem = _path_problem(test.file)
        if problem is not None:
            raise BadReview(f"{file_name}: test '{test.name}': file '{test.file}' {problem}")


def _path_problem(relative_path: str) -> str | None:
    """Why a path from review.json can't be used, as the end of the error line; None when it is fine."""
    if not is_inside(relative_path):  # "../secret.py"
        return "is outside the project"
    if is_in_git_folder(relative_path):  # ".git/config"
        return "is in the .git folder, which a review can't change"
    return None
