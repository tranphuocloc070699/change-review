"""The review API and its error shape, past what the M2 gate checks."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from change_review.adapters.review_store import ReviewStore
from helpers import NOTES, login, review_json

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"


def test_newer_change_makes_view_read_only(client: TestClient, project: Path) -> None:
    (project / NOTES / "010-later.review.json").write_text(review_json(change="010"))
    login(client)

    body = client.get("/api/review").json()

    assert body["read_only"] is True
    assert body["newer_change"] == "010"
    assert body["steps"][0]["actions"] == []


def test_newer_change_ignores_older(store: ReviewStore, project: Path) -> None:
    (project / NOTES / "003-older.review.json").write_text(review_json(change="003"))

    newer = store.newer_change("004")

    assert newer is None


def test_broken_review_is_a_problem(client: TestClient, project: Path) -> None:
    login(client)
    (project / REVIEW).write_text("{ not json")

    response = client.get("/api/review")

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["title"] == "Unprocessable Entity"
    assert body["detail"].startswith("004-maven-tests.review.json: Invalid JSON")


def test_unknown_api_path_is_a_problem(client: TestClient) -> None:
    login(client)

    response = client.get("/api/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


def test_index_without_cookie_is_refused(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 401


def test_open_count_drops_when_decided(client: TestClient, project: Path) -> None:
    path = project / REVIEW
    path.write_text(path.read_text().replace('"id": "base",', '"id": "base", "status": "accepted",'))
    login(client)

    body = client.get("/api/review").json()

    assert body["open_count"] == 5
    assert body["steps"][0]["actions"] == ["reopen"]
