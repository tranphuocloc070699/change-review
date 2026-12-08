"""M5 gate: Accept a test into the project with the ai_generated mark, Reject it, Accept all (PLAN section 7, M5).

A5.1-A5.7 are piece 3's tests on the pure `add_test`; A5.8-A5.11 go through `move_test` and the API on the sample
project; A5.12-A5.13 click in a real browser.
"""

import ast
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.review_context import ReviewContext, open_review
from change_review.actions.test_actions import move_test
from change_review.core.test_source import add_test
from helpers import NOTES, login

pytestmark = pytest.mark.ai_generated

AI = "docs/project-files"
REVIEW = f"{NOTES}/004-maven-tests.review.json"

AI_FILE = """import pytest

from app.maven import MavenAdapter


def make_pom(folder):
    return folder


@pytest.mark.ai_generated
def test_a(tmp_path):
    assert MavenAdapter().detect(make_pom(tmp_path))


@pytest.mark.ai_generated
def test_b():
    assert True


def test_c():
    assert MavenAdapter()
"""

PROJECT_FILE = """import pytest


def test_old():
    assert 1
"""


# A5.1
def test_add_to_new_file() -> None:
    result = add_test(AI_FILE, None, "test_a")

    assert "import pytest" in result.text
    assert "from app.maven import MavenAdapter" in result.text
    assert "def make_pom(folder):" in result.text
    assert "def test_a(tmp_path):" in result.text
    assert "test_b" not in result.text
    assert "test_c" not in result.text


# A5.2
def test_add_to_existing_file() -> None:
    result = add_test(AI_FILE, PROJECT_FILE, "test_b")

    assert result.text.startswith(PROJECT_FILE.rstrip("\n"))
    assert result.text.rstrip("\n").endswith("def test_b():\n    assert True")
    assert result.text.index("def test_old") < result.text.index("def test_b")


# A5.3
def test_add_already_there() -> None:
    existing = PROJECT_FILE + "\n\ndef test_b():\n    assert False\n"

    result = add_test(AI_FILE, existing, "test_b")

    assert result.text == existing
    assert any("already there" in note for note in result.notes)


# A5.4
def test_add_missing_import() -> None:
    result = add_test(AI_FILE, PROJECT_FILE, "test_c")

    lines = result.text.splitlines()
    assert lines[0] == "import pytest"
    assert lines[1] == "from app.maven import MavenAdapter"
    assert result.text.index("from app.maven import MavenAdapter") < result.text.index("def test_old")


# A5.5
def test_add_puts_mark() -> None:
    no_pytest = "def test_old():\n    assert 1\n"

    result = add_test(AI_FILE, no_pytest, "test_c")

    assert "@pytest.mark.ai_generated\ndef test_c():" in result.text
    assert "import pytest" in result.text


# A5.6
def test_add_missing_helper_noted() -> None:
    result = add_test(AI_FILE, PROJECT_FILE, "test_a")

    assert any("make_pom" in note for note in result.notes)
    assert "def make_pom" not in result.text


# A5.7
def test_add_result_is_python() -> None:
    cases = [
        add_test(AI_FILE, None, "test_a"),
        add_test(AI_FILE, None, "test_c"),
        add_test(AI_FILE, PROJECT_FILE, "test_a"),
        add_test(AI_FILE, PROJECT_FILE, "test_c"),
        add_test(AI_FILE, "def test_old():\n    assert 1\n", "test_c"),
    ]

    for result in cases:
        ast.parse(result.text)


def _context(project: Path) -> ReviewContext:
    return open_review(project, "004")


def _version(context: ReviewContext) -> str:
    return context.store.load(context.review_path).version


def _test_status(context: ReviewContext, name: str) -> str:
    for test in context.store.load(context.review_path).review.tests:
        if test.name == name:
            return test.status
    raise AssertionError(f"no test {name}")


# A5.8
def test_accept_test_writes_and_saves(project: Path) -> None:
    context = _context(project)
    assert not (project / "tests/test_maven.py").exists()

    move_test(context, "test_detect_maven_project", "accept", _version(context))

    text = (project / "tests/test_maven.py").read_text()
    assert "def test_detect_maven_project" in text
    assert "def test_list_tests_sorted" not in text
    assert _test_status(context, "test_detect_maven_project") == "accepted"


# A5.9
def test_reject_test_writes_nothing(project: Path) -> None:
    context = _context(project)

    move_test(context, "test_detect_maven_project", "reject", _version(context))

    assert not (project / "tests/test_maven.py").exists()
    assert _test_status(context, "test_detect_maven_project") == "rejected"


# A5.10
def test_accept_test_into_existing_file(project: Path) -> None:
    review = json.loads((project / REVIEW).read_text())
    review["tests"].append({"name": "test_new", "file": "tests/test_existing.py", "checks": "a new one"})
    (project / REVIEW).write_text(json.dumps(review))
    old = (project / "tests/test_existing.py").read_text()
    ai_copy = project / AI / "tests/test_existing.py"
    ai_copy.write_text(old + "\n\ndef test_new():\n    assert True\n")
    context = _context(project)

    move_test(context, "test_new", "accept", _version(context))

    text = (project / "tests/test_existing.py").read_text()
    assert old.strip() in text  # test_old unchanged (the mark's `import pytest` may come above it)
    assert text.rstrip("\n").endswith("def test_new():\n    assert True")


# A5.11
def test_api_accept_test_notes(client: TestClient, project: Path) -> None:
    (project / "tests/test_maven.py").write_text(PROJECT_FILE)
    login(client)
    version = client.get("/api/review").json()["version"]

    response = client.post("/api/tests/test_list_tests_sorted/accept", headers={"If-Match": f'"{version}"'})

    assert response.status_code == 200
    notes = response.json()["notes"]
    assert any("make_pom" in note for note in notes)


ACCEPT_TEST = "Accept: write this test with the ai_generated mark"


# A5.12
@pytest.mark.e2e
def test_e2e_accept_test(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    page.get_by_role("tab", name="Tests · 3").click()
    card = page.get_by_role("article", name="test_no_pom_is_not_maven")

    card.get_by_role("button", name=ACCEPT_TEST).click()

    expect(card.get_by_text("Copied to project", exact=True)).to_be_visible()
    text = (project / "tests/test_maven.py").read_text()
    assert "@pytest.mark.ai_generated\ndef test_no_pom_is_not_maven" in text


# A5.13
@pytest.mark.e2e
def test_e2e_accept_all_tests(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    page.get_by_role("tab", name="Tests · 3").click()

    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Accept all tests (3)").click()

    for name in ["test_detect_maven_project", "test_list_tests_sorted", "test_no_pom_is_not_maven"]:
        card = page.get_by_role("article", name=name)
        expect(card.get_by_text("Copied to project", exact=True)).to_be_visible()
    text = (project / "tests/test_maven.py").read_text()
    ast.parse(text)
    notes = page.get_by_role("note", name="Notes from Accept all tests")
    if notes.count() > 0:
        expect(notes).to_have_count(1)
        assert notes.inner_text().count("make_pom is not in") <= 1  # one line, no repeats
