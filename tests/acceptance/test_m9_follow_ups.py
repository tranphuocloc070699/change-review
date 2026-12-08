"""M9 gate: the follow-ups from the M3-M8 answers (PLAN section 7, M9).

Plex fonts ship in the page (A9.1); the last test run and Done are kept in review.json, so they survive a restart
(A9.2-A9.6). The pill text ("Copied to project") is checked by the changed A4.15, A4.18, A5.12, A5.13 and A8.13.
"""

import dataclasses
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, Request, expect

from change_review.actions.done import begin_wait
from change_review.actions.review_context import open_review
from change_review.actions.review_view import build_view
from change_review.actions.run_tests import run_tests
from change_review.actions.templates import read_template
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from change_review.core.models import review_schema
from helpers import NOTES, TOKEN, login, run_cli

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"
LAST_RUN = {
    "exit_code": 0,
    "summary": "2 passed in 0.01s",
    "output": "..\n2 passed in 0.01s",
    "seconds": 0.03,
    "finished_at": "2026-12-08T14:02:11",
}

# Every face of these families that the page uses, loaded or not. A Plex installed on this computer is not in
# document.fonts (only @font-face rules are), so this list is empty until the page ships the fonts.
LOADED_FAMILIES = """async () => {
  await document.fonts.ready;
  const loaded = [];
  for (const face of document.fonts) {
    if (face.status === "loaded") {
      loaded.push(face.family.replaceAll('"', ""));
    }
  }
  return loaded;
}"""


# A9.1
@pytest.mark.e2e
def test_e2e_plex_fonts_bundled(page: Page, live_server: str) -> None:
    origin = live_server.split("/?")[0]  # "http://127.0.0.1:53122"
    requested: list[str] = []

    def keep(request: Request) -> None:
        requested.append(request.url)

    page.on("request", keep)

    page.goto(live_server)
    expect(page.get_by_role("article", name="TestCase and Adapter").locator("pre")).to_be_visible()
    families = page.evaluate(LOADED_FAMILIES)

    assert "IBM Plex Sans" in families
    assert "IBM Plex Mono" in families
    outside = [url for url in requested if not url.startswith(origin)]
    assert outside == []


# A9.2
def test_last_run_survives_restart(project: Path) -> None:
    context = open_review(project, "004")
    command = [sys.executable, "-c", "print('2 passed in 0.01s')"]
    context = dataclasses.replace(context, settings=context.settings.model_copy(update={"test_command": command}))
    result = run_tests(context)

    restarted = open_review(project, "004")

    assert build_view(restarted).last_run == result
    assert json.loads((project / REVIEW).read_text())["last_run"]["summary"] == "2 passed in 0.01s"


def _new_client(project: Path) -> TestClient:
    """A fresh app on the same project: what `change-review open 004` gives after a restart."""
    app = create_app(AppDeps(context=open_review(project, "004"), token=TOKEN))
    client = TestClient(app, base_url="http://127.0.0.1")
    login(client)
    return client


def _reject_all(client: TestClient) -> None:
    review = client.get("/api/review").json()
    for item in review["steps"]:
        version = client.get("/api/review").json()["version"]
        client.post(f"/api/steps/{item['id']}/reject", headers={"If-Match": f'"{version}"'}).raise_for_status()
    for item in review["tests"]:
        version = client.get("/api/review").json()["version"]
        client.post(f"/api/tests/{item['name']}/reject", headers={"If-Match": f'"{version}"'}).raise_for_status()


# A9.3
def test_done_survives_restart(project: Path) -> None:
    first = _new_client(project)
    _reject_all(first)
    report = first.post("/api/done").json()["report"]

    second = _new_client(project)

    view = second.get("/api/review").json()
    assert view["done"] is True
    assert view["report"] == report
    assert second.post("/api/reopen").status_code == 204
    assert _new_client(project).get("/api/review").json()["done"] is False


# A9.4
def test_open_wait_clears_old_done(project: Path) -> None:
    review = json.loads((project / REVIEW).read_text())
    review["done"] = {"report": "an old report", "at": "2026-12-08T14:02:11"}
    (project / REVIEW).write_text(json.dumps(review))
    context = open_review(project, "004")

    begin_wait(context)

    view = build_view(context)
    assert view.done is False
    assert view.wait is True
    assert json.loads((project / REVIEW).read_text()).get("done") is None


# A9.5
def test_status_has_stored_run(project: Path) -> None:
    review = json.loads((project / REVIEW).read_text())
    review["last_run"] = LAST_RUN
    (project / REVIEW).write_text(json.dumps(review))

    result = run_cli(project, ["status", "004"])

    assert result.returncode == 0
    assert 'run tests: exit 0, "2 passed in 0.01s" (last run 14:02)' in result.stdout.splitlines()


# A9.6
def test_schema_and_rules_name_page_fields() -> None:
    properties = review_schema()["properties"]
    rules = read_template("agents_block.md")

    assert isinstance(properties, dict)
    assert "last_run" in properties
    assert "done" in properties
    assert "`last_run`" in rules
    assert "`done`" in rules
