"""M15 gate: every badge explains itself in a popover that names the real files (PLAN section 7, M15).

The API gives the AI's copy of each step's and test's file (`ai_file`, A15.1). The page shows the text on hover and on
keyboard focus, as a `tooltip` the badge points to with `aria-describedby` (A15.2-A15.5), and pops it in (A15.6).
"""

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Locator, Page, expect

from helpers import login

pytestmark = pytest.mark.ai_generated

ACCEPT = "Accept: copy into the project"
REJECT = "Reject this change"
ACCEPT_TEST = "Accept: write this test with the ai_generated mark"

NOT_IN_PROJECT = (
    "Your project has no src/app/base.py yet. The AI's copy is docs/project-files/src/app/base.py. Accept copies it in."
)
DIFFERENT = (
    "Your project's src/app/__init__.py is not the same as the AI's copy docs/project-files/src/app/__init__.py."
)
COPIED = "You accepted this step. docs/project-files/src/app/base.py was copied to your project as src/app/base.py."
REJECTED = "You rejected this step. src/app/__init__.py was left as it is."
TEST_COPIED = (
    "You accepted this test. test_detect_maven_project was added to your tests/test_maven.py "
    "with the ai_generated mark."
)
NEW_FILE = (
    "Your project has no src/app/base.py yet. This change adds it, and the lines come from the AI's copy "
    "docs/project-files/src/app/base.py."
)
CHANGED = (
    "This change edits your src/app/__init__.py. Red lines are from your last commit, and green lines are from the "
    "AI's copy docs/project-files/src/app/__init__.py."
)
NOT_IN_CHANGE = (
    "No step or test in this change touches tests/test_existing.py. This is the file as it is in your project."
)

# No scroll box clips the popover: the point just inside its right edge is the popover, not the page under it.
ON_TOP_AT_RIGHT_EDGE = """(node) => {
  const box = node.getBoundingClientRect();
  const hit = document.elementFromPoint(box.right - 2, box.top + box.height / 2);
  return box.right <= window.innerWidth && node.contains(hit);
}"""


def _open(page: Page, live_server: str) -> None:
    page.goto(live_server)
    expect(page.get_by_role("article", name="TestCase and Adapter")).to_be_visible()


def _badge(scope: Page | Locator, label: str) -> Locator:
    return scope.get_by_text(label, exact=True)


def _explains(page: Page, badge: Locator, text: str) -> None:
    """Hover the badge: one tooltip with the text, and the badge's description is that text."""
    badge.hover()
    expect(page.get_by_role("tooltip")).to_have_text(text)
    expect(badge).to_have_accessible_description(text)


# A15.1
def test_view_has_ai_file(client: TestClient) -> None:
    login(client)

    view = client.get("/api/review").json()

    steps = {step["id"]: step for step in view["steps"]}
    assert steps["base"]["ai_file"] == "docs/project-files/src/app/base.py"
    for test in view["tests"]:
        assert test["ai_file"] == "docs/project-files/tests/test_maven.py"


# A15.2
@pytest.mark.e2e
def test_e2e_state_badge_on_hover(page: Page, live_server: str) -> None:
    _open(page, live_server)
    card = page.get_by_role("article", name="TestCase and Adapter")

    _explains(page, _badge(card, "Not in the project"), NOT_IN_PROJECT)

    tooltip = page.get_by_role("tooltip")
    tooltip.hover()
    expect(tooltip).to_be_visible()
    assert tooltip.evaluate(ON_TOP_AT_RIGHT_EDGE)
    page.mouse.move(0, 0)
    expect(page.get_by_role("tooltip")).to_have_count(0)


# A15.3
@pytest.mark.e2e
def test_e2e_badge_on_focus_escape_closes(page: Page, live_server: str) -> None:
    _open(page, live_server)
    badge = _badge(page.get_by_role("article", name="Register the adapter"), "Different")

    badge.focus()

    expect(page.get_by_role("tooltip")).to_have_text(DIFFERENT)
    page.keyboard.press("Escape")
    expect(page.get_by_role("tooltip")).to_have_count(0)
    expect(badge).to_be_focused()


# A15.4
@pytest.mark.e2e
def test_e2e_decision_pills_explain(page: Page, live_server: str) -> None:
    _open(page, live_server)
    base = page.get_by_role("article", name="TestCase and Adapter")
    init = page.get_by_role("article", name="Register the adapter")

    base.get_by_role("button", name=ACCEPT).click()
    _explains(page, _badge(base, "Copied to project"), COPIED)
    init.get_by_role("button", name=REJECT).click()
    init.get_by_role("textbox").press("Enter")
    _explains(page, _badge(init, "Rejected"), REJECTED)
    page.get_by_role("tab", name="Tests · 3").click()
    test_card = page.get_by_role("article", name="test_detect_maven_project")
    test_card.get_by_role("button", name=ACCEPT_TEST).click()

    _explains(page, _badge(test_card, "Copied to project"), TEST_COPIED)


# A15.5
@pytest.mark.e2e
def test_e2e_file_kinds_explain(page: Page, live_server: str) -> None:
    _open(page, live_server)
    nav = page.get_by_role("navigation", name="Project files")
    view = page.get_by_role("region", name="File")

    nav.get_by_label("Changed only").check()
    nav.get_by_role("button", name="base.py").click()
    _explains(page, _badge(view, "New file"), NEW_FILE)
    nav.get_by_role("button", name="__init__.py").click()
    _explains(page, _badge(view, "Changed"), CHANGED)
    nav.get_by_label("Changed only").uncheck()
    nav.get_by_role("button", name="tests", exact=True).click()
    nav.get_by_role("button", name="test_existing.py").click()

    _explains(page, _badge(view, "Not in this change"), NOT_IN_CHANGE)


# A15.6
@pytest.mark.e2e
@pytest.mark.parametrize(("motion", "animation"), [("no-preference", "pop-up"), ("reduce", "none")])
def test_e2e_tooltip_pops_in(page: Page, live_server: str, motion: str, animation: str) -> None:
    page.emulate_media(reduced_motion=motion)
    _open(page, live_server)

    _badge(page.get_by_role("article", name="TestCase and Adapter"), "Not in the project").hover()

    tooltip = page.get_by_role("tooltip")
    expect(tooltip).to_be_visible()
    assert tooltip.evaluate("(node) => getComputedStyle(node).animationName") == animation
