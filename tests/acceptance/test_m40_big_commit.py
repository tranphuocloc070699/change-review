"""M40 gate: a commit with many files stays quick, and shows every review it holds (PLAN section 7, M40).

The `project` fixture is a repo whose HEAD is the sample project, with change 004 written on top and not committed.
"""

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.sources import open_commit
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from helpers import NOTES, TOKEN, commit_all, login, review_json

pytestmark = pytest.mark.ai_generated

AI_PACKAGES = ["anthropic", "openai", "google.genai", "any_llm", "acp"]


def _add_review(project: Path, name: str, title: str) -> None:
    (project / NOTES / f"{name}.review.json").write_text(review_json(change="005", title=title))


def _client(project: Path) -> TestClient:
    context = open_commit(project, "HEAD").context
    client = TestClient(create_app(AppDeps(context=context, token=TOKEN)), base_url="http://127.0.0.1")
    login(client)
    return client


# A40.1
def test_commit_with_two_reviews(project: Path) -> None:
    _add_review(project, "005-later", "Add later")
    commit_all(project, "Two changes")
    client = _client(project)

    picks = client.get("/api/picks").json()
    newest = client.get("/api/review").json()
    client.put("/api/pick", json={"id": "004"})
    older = client.get("/api/review").json()

    assert [pick["label"] for pick in picks["picks"]] == ["005 · Add later", "004 · Find a Maven project's tests"]
    assert [pick["range"] for pick in picks["picks"]] == ["review 1 of 2", "review 2 of 2"]
    assert picks["current"] == "005"
    assert newest["title"] == "Add later"
    assert older["title"] == "Find a Maven project's tests"
    assert older["change"] == "004"
    assert older["files"] == newest["files"]
    assert len(client.get("/api/questions").json()) == 6


# A40.2
def test_commit_with_one_review(project: Path) -> None:
    commit_all(project, "One change")
    client = _client(project)

    picks = client.get("/api/picks").json()

    assert [pick["id"] for pick in picks["picks"]] == ["all"]
    assert client.get("/api/review").json()["change"] == "004"


# A40.3
def test_two_reviews_with_one_number(project: Path) -> None:
    _add_review(project, "005-later", "Add later")
    _add_review(project, "005-sooner", "Add sooner")
    commit_all(project, "Two 005s")
    client = _client(project)

    titles: set[str] = set()
    for pick in client.get("/api/picks").json()["picks"]:
        assert client.put("/api/pick", json={"id": pick["id"]}).status_code == 200
        titles.add(client.get("/api/review").json()["title"])

    assert titles == {"Add later", "Add sooner", "Find a Maven project's tests"}


# A40.4
def test_check_loads_no_ai_packages() -> None:
    code = f"import sys, change_review.cli; print([name for name in {AI_PACKAGES} if name in sys.modules])"

    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)

    assert done.stdout.strip() == "[]"


# Is the code of the card named `path` skipped by the browser (off the screen), or drawn?
SKIPPED = """path => {
  const code = document.querySelector(`article[aria-label="${path}"] [data-reveal]`);
  return !code.firstElementChild.checkVisibility({ contentVisibilityAuto: true });
}"""


@pytest.fixture
def big_project(project: Path) -> Iterator[Path]:
    """Twelve more files of 200 lines on top of change 004."""
    for number in range(12):
        lines = "".join(f"VALUE_{line} = {line}\n" for line in range(200))
        (project / f"src/app/big_{number:02}.py").write_text(lines)
    yield project


# A40.5
@pytest.mark.e2e
def test_e2e_off_screen_code_is_skipped(page: Page, big_project: Path, live_server: str) -> None:
    last = "src/app/big_11.py"
    page.goto(live_server)
    card = page.get_by_role("article", name=last)
    expect(card.get_by_role("group", name="Code")).to_be_attached()

    page.wait_for_function(SKIPPED, arg=last)
    card.get_by_role("button", name="Hide code").scroll_into_view_if_needed()
    first_line = card.locator('[data-line="1"]')
    first_line.scroll_into_view_if_needed()

    expect(first_line).to_be_in_viewport()
    assert page.evaluate(SKIPPED, last) is False


# A40.6
@pytest.mark.e2e
def test_e2e_pick_a_review_of_a_commit(page: Page, project: Path, commit_server: str) -> None:
    page.goto(commit_server)
    picker = page.get_by_role("combobox", name="Change")
    expect(page.get_by_role("heading", level=1)).to_have_text("Add later")

    picker.click()
    page.get_by_role("option", name="004 · Find a Maven project's tests").click()

    expect(page.get_by_role("heading", level=1)).to_have_text("Find a Maven project's tests")
    expect(page.get_by_role("img", name="Showing 004")).to_be_visible()
