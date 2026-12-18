"""M3 gate: the read-only page in a real browser, and live reload (PLAN section 7, M3).

Every test opens the page of the `live_server` fixture (tests/conftest.py): a real uvicorn on the sample project.
Elements are found by role and accessible name (PLAN 6.5), never by CSS class.
"""

import json
import subprocess
from pathlib import Path

import pytest
from playwright.sync_api import Browser, ConsoleMessage, Page, expect

from helpers import NOTES, after_side_lines

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]

REVIEW = f"{NOTES}/004-maven-tests.review.json"
REPO = Path(__file__).parents[2]


# A3.1
def test_page_header_and_tabs(page: Page, live_server: str) -> None:
    page.goto(live_server)

    expect(page.get_by_role("heading", name="Find a Maven project's tests")).to_be_visible()
    changes = page.get_by_role("tab", name="Changes · 4")
    expect(changes).to_be_visible()
    expect(page.get_by_role("tab", name="Diagram")).to_be_visible()
    expect(changes).to_have_attribute("aria-selected", "true")


# A3.2
def test_file_cards(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)

    cards = page.get_by_role("article")
    expect(cards).to_have_count(4)
    base = page.get_by_role("article", name="src/app/base.py")
    expect(base.get_by_text("new", exact=True)).to_be_visible()
    maven = page.get_by_role("article", name="src/app/maven.py")
    expect(maven.get_by_text("new", exact=True)).to_be_visible()
    init = page.get_by_role("article", name="src/app/__init__.py")
    expect(init.get_by_text("changed", exact=True)).to_be_visible()
    for card, path in [(base, "src/app/base.py"), (maven, "src/app/maven.py"), (init, "src/app/__init__.py")]:
        code = card.get_by_role("group", name="Code")  # M25: the diff; its after side is the project's file
        assert after_side_lines(code) == (project / path).read_text().splitlines()


# A3.3
def test_code_is_text(page: Page, live_server: str, project: Path) -> None:
    evil = '<img src=x onerror="window.__x=1">'
    (project / "src/app/base.py").write_text(evil)

    page.goto(live_server)

    base = page.get_by_role("article", name="src/app/base.py")
    code = base.get_by_role("group", name="Code")
    expect(code).to_contain_text(evil)
    assert after_side_lines(code) == [evil]
    assert page.evaluate("window.__x") is None


# A3.6
def test_live_reload(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    expect(page.get_by_role("heading", name="Find a Maven project's tests")).to_be_visible()
    page.evaluate("window.__mark = 'still here'")
    review_file = project / REVIEW
    review = json.loads(review_file.read_text())
    review["title"] = "A new title from the agent"

    review_file.write_text(json.dumps(review, indent=2))

    expect(page.get_by_role("heading", name="A new title from the agent")).to_be_visible(timeout=3000)
    assert page.evaluate("window.__mark") == "still here"


# A3.7
def test_reduced_motion(browser: Browser, live_server: str) -> None:
    context = browser.new_context(reduced_motion="reduce")
    page = context.new_page()

    page.goto(live_server)
    card = page.get_by_role("article").first
    expect(card).to_be_visible()

    duration = card.evaluate("element => getComputedStyle(element).transitionDuration")
    context.close()
    assert duration == "0s"


# A3.8
def test_no_console_errors(page: Page, live_server: str) -> None:
    errors: list[str] = []

    def keep_error(message: ConsoleMessage) -> None:
        if message.type == "error":
            errors.append(message.text)

    def keep_page_error(error: Exception) -> None:
        errors.append(str(error))

    page.on("console", keep_error)
    page.on("pageerror", keep_page_error)

    page.goto(live_server)
    expect(page.get_by_role("article")).to_have_count(4)
    page.get_by_role("tab", name="Diagram").click()
    expect(page.get_by_role("tab", name="Diagram")).to_have_attribute("aria-selected", "true")
    page.get_by_role("tab", name="Changes · 4").click()
    expect(page.get_by_role("article", name="src/app/maven.py")).to_be_visible()

    assert errors == []


# A3.9
def test_types_are_fresh() -> None:
    result = subprocess.run(["just", "types-check"], cwd=REPO, capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stdout + result.stderr
