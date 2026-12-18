"""Requests from another web page (PLAN 2.7): the cookie alone is not enough, the `Origin` must be the page's own.

Browsers treat every port of 127.0.0.1 as the same "site", so `SameSite=Strict` still sends our cookie with a request
from a page on http://127.0.0.1:3000 (say, the dev server of the app under review).
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from change_review.adapters.review_store import load_review
from change_review.api.security import is_own_origin
from change_review.core.errors import BadReview
from helpers import NOTES, login, make_project, review_json, run_cli

pytestmark = pytest.mark.ai_generated


def test_api_refuses_other_origin(client: TestClient) -> None:
    login(client)

    response = client.post("/api/run", headers={"Origin": "http://127.0.0.1:3000"})

    assert response.status_code == 403
    assert response.headers["content-type"] == "application/problem+json"
    assert client.get("/api/run/last").json() is None  # the test command did not run


def test_api_allows_own_origin(client: TestClient) -> None:
    login(client)

    response = client.post("/api/run", headers={"Origin": "http://127.0.0.1"})

    assert response.status_code == 200


def test_api_allows_no_origin(client: TestClient) -> None:
    # A same-origin GET from the page, and a tool like curl, send no Origin: the token is the check there.
    login(client)

    response = client.get("/api/review")

    assert response.status_code == 200


def test_is_own_origin() -> None:
    assert is_own_origin("http://127.0.0.1:8765", "127.0.0.1:8765")
    assert not is_own_origin("http://127.0.0.1:3000", "127.0.0.1:8765")
    assert not is_own_origin("https://127.0.0.1:8765", "127.0.0.1:8765")
    assert not is_own_origin("null", "127.0.0.1:8765")  # a sandboxed frame or a file:// page
    assert not is_own_origin(None, "127.0.0.1:8765")


def test_cli_port_out_of_range(project: Path) -> None:
    done = run_cli(project, ["open", "--port", "99999", "--no-browser"])

    assert done.returncode == 2
    assert "0 to 65535" in done.stderr
    assert "Traceback" not in done.stderr


# A note on .git/config would make the page read git's own files.
@pytest.mark.parametrize("file", [".git/config", ".GIT/hooks/pre-commit"])
def test_review_refuses_note_file_in_git_folder(tmp_path: Path, file: str) -> None:
    notes = [{"file": file, "line": 1, "note": "a"}]
    project = make_project(tmp_path, {f"{NOTES}/004-a.review.json": review_json(line_notes=notes)})

    with pytest.raises(BadReview) as error:
        load_review(project / NOTES / "004-a.review.json")

    assert file in str(error.value)
    assert ".git" in str(error.value)


def test_file_view_refuses_git_folder_in_any_case(client: TestClient, project: Path) -> None:
    # A Mac's disk ignores case: ".GIT/config" opens ".git/config" (the fixture is a real repo).
    login(client)

    response = client.get("/api/files/content", params={"path": ".GIT/config"})

    assert response.status_code == 404


HEADERS = {
    "content-security-policy": "frame-ancestors 'none'",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "x-content-type-options": "nosniff",
}


@pytest.mark.parametrize("path", ["/", "/api/review"])
def test_security_headers_on_every_answer(client: TestClient, path: str) -> None:
    login(client)

    response = client.get(path)

    for name, value in HEADERS.items():
        assert response.headers.get(name) == value, name


def test_security_headers_on_a_refusal(client: TestClient) -> None:
    response = client.get("/api/review")  # no cookie: 401

    assert response.status_code == 401
    assert response.headers.get("x-frame-options") == "DENY"
