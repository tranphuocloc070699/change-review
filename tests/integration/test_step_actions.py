"""The parts of a step click: the copy, the guards, the reason, and the If-Match header."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from change_review.actions.guards import load_for_write
from change_review.actions.review_context import open_review
from change_review.actions.step_actions import move_step
from change_review.core.errors import OldChangeReadOnly, VersionConflict
from helpers import NOTES, login, review_json, step

pytestmark = pytest.mark.ai_generated


def test_copy_to_project_makes_folders(project: Path) -> None:
    context = open_review(project, "004")

    context.workspace.copy_to_project("src/app/base.py")

    assert (project / "src/app/base.py").is_file()


def test_old_change_is_refused_before_the_version(project: Path) -> None:
    context = open_review(project, "004")
    (project / NOTES / "010-later.review.json").write_text(review_json(change="010", steps=[step()]))

    with pytest.raises(OldChangeReadOnly, match="change 010 is newer"):
        load_for_write(context, "not-the-version")


def test_stale_version_is_refused_before_any_copy(project: Path) -> None:
    context = open_review(project, "004")

    with pytest.raises(VersionConflict):
        move_step(context, "base", "accept", "0000000000000000")

    assert not (project / "src/app/base.py").exists()


def test_reject_with_blank_reason_keeps_no_reason(project: Path) -> None:
    context = open_review(project, "004")
    version = context.store.load(context.review_path).version

    view = move_step(context, "base", "reject", version, reason="   ")

    assert view.steps[0].status == "rejected"
    assert view.steps[0].reason is None


def test_undo_keeps_the_copied_file(project: Path) -> None:
    context = open_review(project, "004")
    version = context.store.load(context.review_path).version
    accepted = move_step(context, "base", "accept", version)

    view = move_step(context, "base", "reopen", accepted.version)

    assert view.steps[0].status == "open"
    assert (project / "src/app/base.py").is_file()  # git is the undo of a file (README decision 6)


def test_if_match_takes_a_weak_etag(client: TestClient) -> None:
    login(client)
    version = client.get("/api/review").json()["version"]

    response = client.post("/api/steps/base/reject", headers={"If-Match": f'W/"{version}"'})

    assert response.status_code == 200
    assert response.headers["ETag"] == f'"{response.json()["version"]}"'


def test_unknown_move_is_422(client: TestClient) -> None:
    login(client)

    response = client.post("/api/steps/base/delete", headers={"If-Match": '"x"'})

    assert response.status_code == 422
