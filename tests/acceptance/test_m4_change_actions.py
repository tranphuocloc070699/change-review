"""M4 gate: Accept / I typed it / Reject / Undo a step, through the action, the API and the page (PLAN section 7, M4).

A4.1-A4.8 are piece 2's tests, run through `move_step` on the sample project. API tests use the `client` fixture and
send the version they loaded in `If-Match`, like the page does.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.review_context import ReviewContext, open_review
from change_review.actions.step_actions import move_step
from change_review.core.errors import ActionRefused
from helpers import NOTES, login, review_json, step

pytestmark = pytest.mark.ai_generated

AI = "docs/project-files"
REVIEW = f"{NOTES}/004-maven-tests.review.json"


def _context(project: Path) -> ReviewContext:
    return open_review(project, "004")


def _version(context: ReviewContext) -> str:
    return context.store.load(context.review_path).version


def _status(context: ReviewContext, step_id: str) -> str:
    review = context.store.load(context.review_path).review
    for one in review.steps:
        if one.id == step_id:
            return one.status
    raise AssertionError(f"no step {step_id}")


# A4.1
def test_accept_new_file(project: Path) -> None:
    context = _context(project)
    (project / AI / "src/app/deep/new.py").parent.mkdir(parents=True)
    (project / AI / "src/app/deep/new.py").write_text("x = 1\n")
    review = json.loads((project / REVIEW).read_text())
    review["steps"][0]["file"] = "src/app/deep/new.py"
    (project / REVIEW).write_text(json.dumps(review))

    move_step(context, "base", "accept", _version(context))

    assert (project / "src/app/deep/new.py").read_text() == "x = 1\n"


# A4.2
def test_accept_changed_file(project: Path) -> None:
    context = _context(project)

    move_step(context, "init", "accept", _version(context))

    assert (project / "src/app/__init__.py").read_text() == (project / AI / "src/app/__init__.py").read_text()


# A4.3
def test_accept_saves_status(project: Path) -> None:
    context = _context(project)

    move_step(context, "base", "accept", _version(context))

    assert _status(_context(project), "base") == "accepted"


# A4.4
def test_accept_missing_in_project_files(project: Path) -> None:
    context = _context(project)
    (project / AI / "src/app/base.py").unlink()

    with pytest.raises(ActionRefused):
        move_step(context, "base", "accept", _version(context))

    assert _status(context, "base") == "open"


# A4.5
def test_typed_same(project: Path) -> None:
    context = _context(project)

    move_step(context, "maven", "typed", _version(context))

    assert _status(context, "maven") == "typed"


# A4.6
def test_typed_different(project: Path) -> None:
    context = _context(project)

    with pytest.raises(ActionRefused, match="differs from project-files"):
        move_step(context, "init", "typed", _version(context))

    assert _status(context, "init") == "open"


# A4.7
def test_typed_missing(project: Path) -> None:
    context = _context(project)

    with pytest.raises(ActionRefused, match="not in the project yet"):
        move_step(context, "base", "typed", _version(context))

    assert _status(context, "base") == "open"


# A4.8
def test_reject_writes_nothing(project: Path) -> None:
    context = _context(project)

    move_step(context, "base", "reject", _version(context))

    assert not (project / "src/app/base.py").exists()
    assert _status(context, "base") == "rejected"


def _post(client: TestClient, path: str, body: dict | None = None, version: str | None = "auto") -> dict:
    if version == "auto":
        version = client.get("/api/review").json()["version"]
    headers = {} if version is None else {"If-Match": f'"{version}"'}
    response = client.post(path, json=body, headers=headers)
    return {"status": response.status_code, "body": response.json()}


# A4.9
def test_api_unknown_step(client: TestClient) -> None:
    login(client)

    answer = _post(client, "/api/steps/nope/accept")

    assert answer["status"] == 404
    assert "nope" in answer["body"]["detail"]


# A4.10
def test_api_refused_is_409(client: TestClient) -> None:
    login(client)

    answer = _post(client, "/api/steps/init/typed")

    assert answer["status"] == 409
    assert "differs from project-files" in answer["body"]["detail"]
    steps = client.get("/api/review").json()["steps"]
    assert steps[2]["status"] == "open"


# A4.11
def test_api_needs_if_match(client: TestClient) -> None:
    login(client)

    answer = _post(client, "/api/steps/base/accept", version=None)

    assert answer["status"] == 428


# A4.12
def test_api_stale_version(client: TestClient, project: Path) -> None:
    login(client)
    old = client.get("/api/review").json()["version"]
    (project / REVIEW).write_text((project / REVIEW).read_text() + "\n")  # another program writes the file

    answer = _post(client, "/api/steps/base/accept", version=old)

    assert answer["status"] == 409
    assert "changed on disk" in answer["body"]["detail"]


# A4.13
def test_api_illegal_move(client: TestClient) -> None:
    login(client)
    _post(client, "/api/steps/base/accept")

    answer = _post(client, "/api/steps/base/reject")

    assert answer["status"] == 409


# A4.14
def test_reject_with_reason_and_reopen(client: TestClient) -> None:
    login(client)

    rejected = _post(client, "/api/steps/init/reject", {"reason": "too big"})
    reopened = _post(client, "/api/steps/init/reopen")

    init = rejected["body"]["steps"][2]
    assert init["status"] == "rejected"
    assert init["reason"] == "too big"
    init = reopened["body"]["steps"][2]
    assert init["status"] == "open"
    assert init["reason"] is None


def _add_newer_change(project: Path) -> None:
    later = review_json(change="010", title="Later", steps=[step(id="x", file="src/app/x.py")])
    (project / NOTES / "010-later.review.json").write_text(later)


# A4.20
def test_api_old_change_read_only(client: TestClient, project: Path) -> None:
    _add_newer_change(project)
    login(client)

    view = client.get("/api/review").json()
    answer = _post(client, "/api/steps/base/accept")

    assert view["read_only"] is True
    assert view["newer_change"] == "010"
    for item in [*view["steps"], *view["tests"]]:
        assert item["actions"] == []
    assert answer["status"] == 409
    assert "010" in answer["body"]["detail"]
    assert not (project / "src/app/base.py").exists()


ACCEPT = "Accept: copy into the project"


# A4.15
@pytest.mark.e2e
def test_e2e_accept_step(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    base = page.get_by_role("article", name="TestCase and Adapter")

    base.get_by_role("button", name=ACCEPT).click()

    expect(base.get_by_text("Copied to project", exact=True)).to_be_visible()
    expect(base.get_by_role("button", name="Undo")).to_be_visible()
    assert (project / "src/app/base.py").read_text() == (project / AI / "src/app/base.py").read_text()


# A4.16
@pytest.mark.e2e
def test_e2e_typed_refused(page: Page, live_server: str) -> None:
    page.goto(live_server)
    init = page.get_by_role("article", name="Register the adapter")

    init.get_by_role("button", name="I typed it").click()

    expect(init.get_by_role("alert")).to_contain_text("differs from project-files")
    expect(init.get_by_role("button", name="I typed it")).to_be_visible()


# A4.17
@pytest.mark.e2e
def test_e2e_reject_persists(page: Page, live_server: str) -> None:
    page.goto(live_server)
    init = page.get_by_role("article", name="Register the adapter")

    init.get_by_role("button", name="Reject this change").click()
    reason = init.get_by_role("textbox", name="Why? (optional)")
    reason.fill("too big")
    reason.press("Enter")

    expect(init.get_by_text("Rejected", exact=True)).to_be_visible()
    expect(init).to_contain_text("too big")
    page.reload()
    init = page.get_by_role("article", name="Register the adapter")
    expect(init.get_by_text("Rejected", exact=True)).to_be_visible()


# A4.18
@pytest.mark.e2e
def test_e2e_accept_all_changes(page: Page, live_server: str) -> None:
    page.goto(live_server)
    base = page.get_by_role("article", name="TestCase and Adapter")
    base.get_by_role("button", name=ACCEPT).click()
    expect(base.get_by_text("Copied to project", exact=True)).to_be_visible()

    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Accept all changes (2)").click()

    for title in ["TestCase and Adapter", "MavenAdapter", "Register the adapter"]:
        card = page.get_by_role("article", name=title)
        expect(card.get_by_text("Copied to project", exact=True)).to_be_visible()
    page.get_by_role("button", name="More actions").click()
    expect(page.get_by_role("menuitem", name="Accept all changes (0)")).to_be_disabled()


# A4.19
@pytest.mark.e2e
def test_e2e_menu_closes(page: Page, live_server: str) -> None:
    page.goto(live_server)
    more = page.get_by_role("button", name="More actions")

    more.click()
    expect(page.get_by_role("menu")).to_be_visible()
    page.get_by_role("heading", name="Find a Maven project's tests").click()
    expect(page.get_by_role("menu")).to_have_count(0)
    more.click()
    expect(page.get_by_role("menu")).to_be_visible()
    page.keyboard.press("Escape")

    expect(page.get_by_role("menu")).to_have_count(0)
    expect(more).to_be_focused()


# A4.21
@pytest.mark.e2e
def test_e2e_old_change_read_only(page: Page, live_server: str, project: Path) -> None:
    _add_newer_change(project)

    page.goto(live_server)

    banner = page.get_by_role("status")
    expect(banner).to_have_text("Read-only: change 010 is newer. Ask your agent for a new change to redo it.")
    expect(page.get_by_role("button", name=ACCEPT)).to_have_count(0)
    page.get_by_role("button", name="More actions").click()
    expect(page.get_by_role("menuitem", name="Accept all changes (0)")).to_be_disabled()
