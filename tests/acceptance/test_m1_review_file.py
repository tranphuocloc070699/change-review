"""M1 gate: find, load and save a review file safely; only legal status moves (PLAN section 7, M1).

A1.1 to A1.8 are the 8 tests of docs/pieces/00-review-file.md section 2, with the same names.
"""

import json
import os
from pathlib import Path

import pytest

from change_review.adapters.review_store import ReviewStore, find_review
from change_review.core.errors import BadReview, IllegalMove, ReviewNotFound, TwoReviews, VersionConflict
from change_review.core.status import STEP_MOVES, TEST_MOVES, move
from change_review.settings import Settings, load_settings
from helpers import NOTES, entry, layer_breaks, make_project, review_json, step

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
    steps = [step(id="base"), step(id="init", file="src/app/__init__.py", kind="changed")]
    tests = [entry(name="test_a"), entry(name="test_b"), entry(name="test_c")]
    text = review_json(steps=steps, tests=tests)
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": text})
    store = ReviewStore(project, Settings())

    loaded = store.load(project / NOTES / "004-maven-tests.review.json")

    assert loaded.review.title == "Find a Maven project's tests"
    assert len(loaded.review.steps) == 2
    assert len(loaded.review.tests) == 3
    statuses = [s.status for s in loaded.review.steps] + [t.status for t in loaded.review.tests]
    assert statuses == ["open"] * 5


# A1.6
def test_load_review_bad_json(tmp_path: Path) -> None:
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": "{ broken"})
    store = ReviewStore(project, Settings())

    with pytest.raises(BadReview) as error:
        store.load(project / NOTES / "004-maven-tests.review.json")

    assert "004-maven-tests.review.json" in str(error.value)


# A1.7
def test_load_review_missing_field(tmp_path: Path) -> None:
    no_file = step()
    del no_file["file"]
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": review_json(steps=[no_file])})
    store = ReviewStore(project, Settings())

    with pytest.raises(BadReview) as error:
        store.load(project / NOTES / "004-maven-tests.review.json")

    assert "file" in str(error.value)


# A1.8
@pytest.mark.parametrize("outside", ["../secret.py", "/etc/hosts"])
def test_load_review_path_outside_project(tmp_path: Path, outside: str) -> None:
    text = review_json(steps=[step(file=outside)])
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": text})
    store = ReviewStore(project, Settings())

    with pytest.raises(BadReview) as error:
        store.load(project / NOTES / "004-maven-tests.review.json")

    assert outside in str(error.value)


# A1.9
def test_save_round_trip_keeps_unknown_fields(tmp_path: Path) -> None:
    text = review_json(notes_for_ai="x")
    project = make_project(tmp_path, {f"{NOTES}/004-maven-tests.review.json": text})
    path = project / NOTES / "004-maven-tests.review.json"
    store = ReviewStore(project, Settings())
    loaded = store.load(path)
    loaded.review.steps[0].status = "accepted"

    store.save(path, loaded.review, loaded.version)

    again = store.load(path)
    assert again.review.steps[0].status == "accepted"
    assert json.loads(path.read_text())["notes_for_ai"] == "x"


# A1.10
def test_save_refuses_stale_version(project: Path, store: ReviewStore) -> None:
    path = project / NOTES / "004-maven-tests.review.json"
    loaded = store.load(path)
    other_write = path.read_text().replace("Find a Maven", "Find all Maven")
    path.write_text(other_write)
    loaded.review.steps[0].status = "accepted"

    with pytest.raises(VersionConflict):
        store.save(path, loaded.review, loaded.version)

    assert path.read_text() == other_write


# A1.11
def test_save_is_atomic(project: Path, store: ReviewStore, monkeypatch: pytest.MonkeyPatch) -> None:
    path = project / NOTES / "004-maven-tests.review.json"
    before = path.read_text()
    loaded = store.load(path)
    loaded.review.steps[0].status = "accepted"

    def broken_replace(source: object, target: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken_replace)
    with pytest.raises(OSError):
        store.save(path, loaded.review, loaded.version)

    assert path.read_text() == before
    assert list(path.parent.glob("*.tmp")) == []


def _every_legal_move() -> list[tuple[str, str, str, str]]:
    """Each row of both tables: ("step", "open", "accept", "accepted"), ..."""
    rows = []
    for (status, move_name), target in STEP_MOVES.items():
        rows.append(("step", status, move_name, target))
    for (status, move_name), target in TEST_MOVES.items():
        rows.append(("test", status, move_name, target))
    return rows


# A1.12
@pytest.mark.parametrize(("kind", "status", "move_name", "target"), _every_legal_move())
def test_status_moves(kind: str, status: str, move_name: str, target: str) -> None:
    new_status = move(status, move_name, kind)  # type: ignore[arg-type]

    assert new_status == target


# A1.13
@pytest.mark.parametrize(
    ("kind", "status", "move_name"),
    [("step", "accepted", "reject"), ("step", "rejected", "accept"), ("test", "open", "typed")],
)
def test_illegal_moves(kind: str, status: str, move_name: str) -> None:
    with pytest.raises(IllegalMove) as error:
        move(status, move_name, kind)  # type: ignore[arg-type]

    assert status in str(error.value)
    assert move_name in str(error.value)


# A1.14
def test_settings_defaults_and_override(tmp_path: Path) -> None:
    plain = make_project(tmp_path, {})
    custom = tmp_path / "custom"
    custom.mkdir()
    (custom / "change-review.toml").write_text('ai_dir = "ai"\n')

    defaults = load_settings(plain)
    changed = load_settings(custom)

    assert defaults.ai_dir == "docs/project-files"
    assert defaults.notes_dir == "docs/project-files/changes"
    assert defaults.test_command == ["just", "test"]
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
