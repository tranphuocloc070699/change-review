"""M27 gate: the page reads git; no Accept, no copies (PLAN section 7, M27).

The `project` fixture is a repo whose HEAD is the sample project, with change 004 written on top and not committed.
A27.1-A27.8 go through the API and the CLI; A27.9-A27.10 click in a real browser.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.run_tests import run_tests
from change_review.actions.sources import open_branch, open_commit, open_work
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from change_review.core.errors import NoChanges
from helpers import NOTES, TOKEN, commit_all, git, login, review_json, run_cli

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"
CHANGED = ["src/app/__init__.py", "src/app/base.py", "src/app/maven.py", "tests/test_maven.py"]


def _client(context: object) -> TestClient:
    client = TestClient(create_app(AppDeps(context=context, token=TOKEN)), base_url="http://127.0.0.1")  # type: ignore[arg-type]
    login(client)
    return client


def _files(client: TestClient) -> dict[str, tuple[str, int, int]]:
    """{"src/app/base.py": ("new", 9, 0)}: each card's kind and its + / - counts."""
    found: dict[str, tuple[str, int, int]] = {}
    for card in client.get("/api/review").json()["files"]:
        found[card["path"]] = (card["kind"], card["added"], card["removed"])
    return found


# A27.1
def test_open_lists_uncommitted_changes(project: Path) -> None:
    (project / "tests/test_existing.py").unlink()

    files = _files(_client(open_work(project).context))

    assert sorted(files) == sorted([*CHANGED, "tests/test_existing.py"])
    assert files["src/app/base.py"][0] == "new"
    assert files["src/app/__init__.py"] == ("changed", 3, 1)
    assert files["tests/test_existing.py"][0] == "deleted"
    assert files["tests/test_existing.py"][1] == 0
    assert files["tests/test_existing.py"][2] > 0


# A27.2
def test_review_file_gives_notes(client: TestClient) -> None:
    login(client)

    view = client.get("/api/review").json()
    content = client.get("/api/files/content", params={"path": "src/app/maven.py"}).json()
    questions = client.get("/api/questions").json()

    assert view["title"] == "Find a Maven project's tests"
    assert view["change"] == "004"
    assert view["review_file"] == REVIEW
    assert REVIEW not in [card["path"] for card in view["files"]]
    assert [note["line"] for note in content["line_notes"]] == [6, 7, 8, 12, 13, 14]
    assert len(questions) == 6


# A27.3
def test_no_review_file_uses_label(project: Path) -> None:
    (project / REVIEW).unlink()
    client = _client(open_work(project).context)

    view = client.get("/api/review").json()

    assert view["title"] == "Uncommitted changes since HEAD"
    assert view["change"] is None
    assert client.get("/api/questions").json() == []
    assert client.get("/api/files/content", params={"path": "src/app/maven.py"}).json()["line_notes"] == []


# A27.4
def test_commit_source(project: Path) -> None:
    commit_all(project, "Add MavenAdapter")
    (project / "src/app/later.py").write_text("x = 1\n")  # uncommitted work: not part of the commit

    session = open_commit(project, "HEAD")
    client = _client(session.context)

    view = client.get("/api/review").json()
    assert sorted(_files(client)) == CHANGED
    assert view["source"] == "commit"
    assert view["label"].endswith(": Add MavenAdapter")
    assert view["title"] == "Find a Maven project's tests"
    assert session.lines[0].startswith("worktree: .change-review/worktrees/commit-")
    assert (session.context.after / "src/app/base.py").is_file()
    assert not (session.context.after / "src/app/later.py").exists()
    assert "ADAPTERS = []" in str(client.get("/api/files/content", params={"path": "src/app/__init__.py"}).json())


# A27.5
def test_branch_source(project: Path) -> None:
    git(project, "checkout", "--quiet", "-b", "feature")
    commit_all(project, "Add MavenAdapter")
    git(project, "checkout", "--quiet", "main")

    session = open_branch(project, "feature", fetch=False)
    result = run_tests(session.context)

    assert sorted(_files(_client(session.context))) == CHANGED
    assert session.lines == ["worktree: .change-review/worktrees/branch-feature"]
    assert result.exit_code == 0
    assert (project / ".change-review/worktrees/branch-feature/src/app/maven.py").is_file()
    assert not (project / "src/app/maven.py").exists()


# A27.6
def test_nothing_changed(project: Path) -> None:
    commit_all(project, "everything")

    with pytest.raises(NoChanges, match=r"Nothing changed since HEAD\."):
        open_work(project)
    done = run_cli(project, ["open", "--no-browser"])

    assert done.returncode == 1
    assert "Nothing changed since HEAD." in done.stderr


# A27.7
def test_removed_routes_and_commands(client: TestClient, project: Path) -> None:
    login(client)

    accept = client.post("/api/steps/maven/accept")
    done = client.post("/api/done")
    status = run_cli(project, ["status", "004"])
    help_text = run_cli(project, ["open", "--help"]).stdout

    assert accept.status_code in (404, 405)
    assert done.status_code in (404, 405)
    assert status.returncode == 2
    assert "--base" in help_text
    assert "--wait" not in help_text


# A27.8
def test_old_review_file_loads(project: Path) -> None:
    old = review_json(
        steps=[{"id": "base", "file": "src/app/base.py", "kind": "new", "title": "T", "purpose": "p", "how": "h"}],
        tests=[{"name": "test_a", "file": "tests/test_maven.py", "checks": "c"}],
        done={"report": "change 004: ...", "at": "2026-12-08T14:05:40"},
        line_notes=[{"file": "src/app/base.py", "line": 3, "note": "an old note"}],
    )
    (project / REVIEW).write_text(old)
    client = _client(open_work(project).context)

    view = client.get("/api/review").json()
    content = client.get("/api/files/content", params={"path": "src/app/base.py"}).json()

    assert view["title"] == "Find a Maven project's tests"
    assert content["line_notes"] == [{"line": 3, "note": "an old note"}]


def test_broken_review_is_a_problem(client: TestClient, project: Path) -> None:
    login(client)
    (project / REVIEW).write_text("{ not json")

    response = client.get("/api/review")

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"].startswith("004-maven-tests.review.json: Invalid JSON")


def test_unknown_api_path_is_a_problem(client: TestClient) -> None:
    login(client)

    response = client.get("/api/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


def test_index_without_cookie_is_refused(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 401


def test_highest_review_number_wins(project: Path) -> None:
    (project / NOTES / "005-later.review.json").write_text(review_json(change="005", title="Later"))

    view = _client(open_work(project).context).get("/api/review").json()

    assert view["change"] == "005"
    assert view["title"] == "Later"


def test_untracked_state_never_shows(client: TestClient, project: Path) -> None:
    login(client)
    client.post("/api/questions/1/answer", json={"picked": [0]})

    paths = [card["path"] for card in client.get("/api/review").json()["files"]]

    assert (project / ".change-review/answers").is_dir()
    assert not [path for path in paths if path.startswith(".change-review")]


def test_not_a_repo(tmp_path: Path) -> None:
    done = run_cli(tmp_path, ["open", "--no-browser"])

    assert done.returncode == 1
    assert "not in a git repo" in done.stderr


def test_commit_unknown_ref(project: Path) -> None:
    done = run_cli(project, ["commit", "nope", "--no-browser"])

    assert done.returncode == 1
    assert "No branch or commit 'nope'" in done.stderr


def test_repo_with_no_commit(tmp_path: Path) -> None:
    git(tmp_path, "init", "--quiet")

    done = run_cli(tmp_path, ["open", "--no-browser"])

    assert done.returncode == 1
    assert "no commit yet" in done.stderr
    assert "Fetch" not in done.stderr


# A27.9
@pytest.mark.e2e
def test_e2e_file_cards(page: Page, live_server: str) -> None:
    page.goto(live_server)

    expect(page.get_by_role("article")).to_have_count(4)
    for path in CHANGED:
        expect(page.get_by_role("article", name=path)).to_be_visible()
    init = page.get_by_role("article", name="src/app/__init__.py").get_by_role("group", name="Code")
    expect(init.locator("[data-sign='+']").first).to_be_visible()
    expect(init.locator("[data-sign='-']").first).to_be_visible()
    maven = page.get_by_role("article", name="src/app/maven.py")
    expect(maven.get_by_role("button", name="Explain line 13")).to_be_visible()
    notes = maven.get_by_role("button", name=re.compile(r"^Explain line \d+$"))
    expect(notes).to_have_count(6)  # line notes 6, 7, 8, 12, 13, 14
    expect(page.get_by_role("button", name=re.compile("accept", re.IGNORECASE))).to_have_count(0)


# A27.10
@pytest.mark.e2e
def test_e2e_menu_keeps_run_tests(page: Page, live_server: str) -> None:
    page.goto(live_server)
    expect(page.get_by_role("article")).to_have_count(4)

    page.get_by_role("button", name="More actions").click()

    items = page.get_by_role("menu", name="More actions").locator("[role=menuitem], [role=menuitemradio]")
    expect(items).to_have_text(["Run tests", "Theme: system", "Theme: light", "Theme: dark"])
    expect(page.get_by_role("menuitem", name="Accept all", exact=False)).to_have_count(0)
    expect(page.get_by_role("tab")).to_have_text(["Changes · 4", "Diagram", "Questions"])
    expect(page.get_by_role("tab", name="Tests")).to_have_count(0)
