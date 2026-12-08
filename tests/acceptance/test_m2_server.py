"""M2 gate: the server, the read API, `change-review open` and the local-only security (PLAN section 7, M2).

API tests use the `client` fixture (tests/conftest.py) and log in with `login(client)`, except the token tests.
CLI tests start the real command in a subprocess, in a copy of the sample project.
"""

import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from change_review.core.test_source import find_test_function
from helpers import NOTES, TOKEN, first_line, login, run_cli

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"

TEST_FILE = """import pytest

from app.maven import MavenAdapter


def make_pom(folder):
    return folder


@pytest.mark.ai_generated
@pytest.mark.parametrize("n", [1, 2])
def test_a(n):
    assert make_pom(n)


def test_b():
    assert True
"""


# A2.1
def test_find_test_function_with_decorator() -> None:
    code = find_test_function(TEST_FILE, "test_a")

    assert code == (
        '@pytest.mark.ai_generated\n@pytest.mark.parametrize("n", [1, 2])\ndef test_a(n):\n    assert make_pom(n)\n'
    )


# A2.2
def test_find_test_function_missing() -> None:
    code = find_test_function(TEST_FILE, "test_c")

    assert code is None


# A2.3
def test_api_review_shape(client: TestClient) -> None:
    login(client)

    response = client.get("/api/review")

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Find a Maven project's tests"
    assert len(body["steps"]) == 3
    for step in body["steps"]:
        assert step["code"]
        assert step["state"] in ("missing", "same", "different")
        assert step["actions"] == ["accept", "typed", "reject"]
    assert len(body["tests"]) == 3
    for test in body["tests"]:
        assert f"def {test['name']}(" in test["code"]
    assert body["tests"][0]["code"].startswith("@pytest.mark.ai_generated\ndef test_detect_maven_project")
    # An ETag is a quoted string (RFC 9110 section 8.8.3); inside the quotes is the version.
    assert response.headers["ETag"] == f'"{body["version"]}"'
    assert body["open_count"] == 6


# A2.4
def test_step_states(client: TestClient) -> None:
    login(client)

    body = client.get("/api/review").json()

    states = {step["id"]: step["state"] for step in body["steps"]}
    assert states == {"base": "missing", "maven": "same", "init": "different"}


# A2.5
def test_missing_in_project_files_is_a_warning(client: TestClient, project: Path) -> None:
    (project / "docs/project-files/src/app/base.py").unlink()
    login(client)

    response = client.get("/api/review")

    assert response.status_code == 200
    base = response.json()["steps"][0]
    assert base["code"] is None
    assert "docs/project-files/src/app/base.py" in base["warning"]


# A2.6
def test_api_needs_token(client: TestClient) -> None:
    response = client.get("/api/review")

    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"


# A2.7
def test_token_sets_cookie(client: TestClient) -> None:
    good = client.get(f"/?token={TOKEN}", follow_redirects=False)
    bad = client.get("/?token=wrong", follow_redirects=False)

    assert good.status_code == 303
    assert good.headers["location"] == "/"
    cookie = good.headers["set-cookie"]
    assert "cr_token=" in cookie
    assert "HttpOnly" in cookie
    # Starlette writes "SameSite=strict"; the value ignores case (RFC 6265bis).
    assert "samesite=strict" in cookie.lower()
    assert bad.status_code == 401


# A2.8
def test_host_check(client: TestClient) -> None:
    login(client)

    response = client.get("/api/review", headers={"Host": "evil.example"})

    assert response.status_code == 400


# A2.10
def test_index_served(client: TestClient) -> None:
    login(client)

    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "/assets/" in response.text


# A2.11
def test_cli_unknown_number(project: Path) -> None:
    result = run_cli(project, ["open", "009", "--no-browser"])

    assert result.returncode == 1
    assert "009" in result.stderr
    assert "Review page:" not in result.stdout


# A2.12
def test_cli_bad_review(project: Path) -> None:
    (project / REVIEW).write_text("{ not json")

    result = run_cli(project, ["open", "004", "--no-browser"])

    assert result.returncode == 1
    assert "004-maven-tests.review.json" in result.stderr


# A2.13
def test_cli_open_serves(project: Path) -> None:
    process = subprocess.Popen(
        [sys.executable, "-m", "change_review", "open", "004", "--no-browser", "--port", "0"],
        cwd=project,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        line = first_line(process, timeout=10)

        url = line.removeprefix("Review page: ").strip()
        response = httpx.get(url, follow_redirects=True, timeout=10)

        assert line.startswith("Review page: http://127.0.0.1:")
        assert "/?token=" in url
        assert response.status_code == 200
    finally:
        process.kill()
        process.wait(timeout=10)
