"""M1 gate: find and load a review file safely (PLAN section 7, M1; since M27 only the agent writes it).

A1.1 to A1.8 are the 8 tests of docs/pieces/00-review-file.md section 2, with the same names.
"""

from pathlib import Path

import pytest

from change_review.adapters.review_store import find_review, load_review
from change_review.core.errors import BadReview, ReviewNotFound, TwoReviews
from change_review.settings import Settings, load_settings
from helpers import NOTES, layer_breaks, make_project, review_json

pytestmark = pytest.mark.ai_generated

SRC = Path(__file__).resolve().parents[2] / "src/change_review"


# A1.1
def test_find_review_by_number(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": review_json()})

    path = find_review(project, Settings(), "004")

    assert path == project / NOTES / "004-maven-tests.review.json"


# A1.2
def test_find_review_short_number(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": review_json()})

    path = find_review(project, Settings(), "4")

    assert path == project / NOTES / "004-maven-tests.review.json"


# A1.3
def test_find_review_missing(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": review_json()})

    with pytest.raises(ReviewNotFound) as error:
        find_review(project, Settings(), "009")

    assert "009" in str(error.value)


# A1.4
def test_find_review_two_files(tmp_path: Path) -> None:
    project = make_project(
        tmp_path,
        {f"{NOTES}/004-a.review.json": review_json(), f"{NOTES}/004-b.review.json": review_json()},
    )

    with pytest.raises(TwoReviews) as error:
        find_review(project, Settings(), "004")

    assert "004-a.review.json" in str(error.value)
    assert "004-b.review.json" in str(error.value)


# A1.5
def test_load_review(tmp_path: Path) -> None:
    notes = [{"file": "src/app/base.py", "line": 3, "note": "a"}, {"file": "src/app/base.py", "line": 6, "note": "b"}]
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": review_json(line_notes=notes)})

    review = load_review(project / NOTES / "004-maven-tests.review.json")

    assert review.title == "Find a Maven project's tests"
    assert [note.line for note in review.line_notes] == [3, 6]
    assert review.questions == []


# A1.6
def test_load_review_bad_json(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": "{ broken"})

    with pytest.raises(BadReview) as error:
        load_review(project / NOTES / "004-maven-tests.review.json")

    assert "004-maven-tests.review.json" in str(error.value)


# A1.7
def test_load_review_missing_field(tmp_path: Path) -> None:
    no_file = [{"line": 3, "note": "a"}]
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": review_json(line_notes=no_file)})

    with pytest.raises(BadReview) as error:
        load_review(project / NOTES / "004-maven-tests.review.json")

    assert "file" in str(error.value)


# A1.8
@pytest.mark.parametrize("outside", ["../secret.py", "/etc/hosts"])
def test_load_review_path_outside_project(tmp_path: Path, outside: str) -> None:
    text = review_json(line_notes=[{"file": outside, "line": 1, "note": "a"}])
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": text})

    with pytest.raises(BadReview) as error:
        load_review(project / NOTES / "004-maven-tests.review.json")

    assert outside in str(error.value)


# A1.14
def test_settings_defaults_and_override(tmp_path: Path) -> None:
    plain = make_project(tmp_path, {})
    custom = tmp_path / "custom"
    custom.mkdir()
    (custom / "change-review.toml").write_text('ai_dir = "ai"\n')

    defaults = load_settings(plain)
    changed = load_settings(custom)

    assert defaults.ai_dir is None  # unused since M27, still read from an old toml
    assert defaults.test_folder == "."
    assert defaults.notes_dir == "docs/project-files/changes"
    assert defaults.test_command is None  # M33: not set -> Run tests finds it (was ["just", "test"])
    assert defaults.test_timeout == 600
    assert defaults.test_mark == "ai_generated"
    assert defaults.goal_files == ["docs/pieces/README.md"]
    assert defaults.chat.agent == "agy"
    assert defaults.chat.command == ["agy", "--mode", "accept-edits", "-p", "{prompt}"]
    assert defaults.chat.timeout == 300
    assert changed.ai_dir == "ai"
    assert changed.notes_dir == "docs/project-files/changes"


# A1.15
def test_layers_import_rule() -> None:
    breaks = layer_breaks(SRC)

    assert breaks == []
