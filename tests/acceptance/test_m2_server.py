"""M2 gate: the server, the read API, `change-review open` and the local-only security (PLAN section 7, M2).

API tests use the `client` fixture (tests/conftest.py) and log in with `login(client)`, except the token tests.
CLI tests start the real command in a subprocess, in a copy of the sample project.
"""

import subprocess
import sys
from pathlib import Path

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from helpers import NOTES, TOKEN, first_line, login, run_cli

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"


# A2.3
def test_api_review_shape(client: TestClient) -> None:
    login(client)

    response = client.get("/api/review")

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Find a Maven project's tests"
    assert body["source"] == "work"
    assert body["change"] == "004"
    paths = [card["path"] for card in body["files"]]
    assert paths == ["src/app/__init__.py", "src/app/base.py", "src/app/maven.py", "tests/test_maven.py"]
    assert body["last_run"] is None
    assert body["running"] is False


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


# A2.12
def test_cli_bad_review(project: Path) -> None:
    (project / REVIEW).write_text("{ not json")

    result = run_cli(project, ["open", "--no-browser"])

    assert result.returncode == 1
    assert "004-maven-tests.review.json" in result.stderr
    assert "Review page:" not in result.stdout


# A2.13
def test_cli_open_serves(project: Path) -> None:
    process = subprocess.Popen(
        [sys.executable, "-m", "change_review", "open", "--no-browser", "--port", "0"],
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
