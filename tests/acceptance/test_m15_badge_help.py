"""M15 gate: every badge explains itself in a popover that names the real files (PLAN section 7, M15).

The kind badges (`new`, `changed` on a file card; `New file`, `Changed`, `Not in this change` in the file view) show
their text on hover and on keyboard focus, as a `tooltip` the badge points to with `aria-describedby` (A15.2-A15.5),
and pop it in (A15.6).
"""

import pytest
from playwright.sync_api import Locator, Page, expect

pytestmark = pytest.mark.ai_generated

NEW_FILE = "This change adds src/app/base.py. Every line is new."
CHANGED = "This change edits src/app/__init__.py. Red lines are the old side, green lines are the new side."
NOT_IN_CHANGE = "This change doesn't touch tests/test_existing.py. This is the file as it is now."

# No scroll box clips the popover: the point just inside its right edge is the popover, not the page under it.
ON_TOP_AT_RIGHT_EDGE = """(node) => {
  const box = node.getBoundingClientRect();
  const hit = document.elementFromPoint(box.right - 2, box.top + box.height / 2);
  return box.right <= window.innerWidth && node.contains(hit);
}"""


def _open(page: Page, live_server: str) -> None:
    """Open the page and wait until every card shows its code and stands still: a card above that grows when its code
    comes in pushes the badges below away from the mouse."""
    page.goto(live_server)
    expect(page.get_by_role("article")).to_have_count(4)
    for card in page.get_by_role("article").all():
        expect(card.get_by_role("group", name="Code").locator("[data-sign]").first).to_be_visible()
    page.evaluate("() => Promise.all(document.getAnimations().map((animation) => animation.finished))")


def _badge(scope: Page | Locator, label: str) -> Locator:
    return scope.get_by_text(label, exact=True)


def _explains(page: Page, badge: Locator, text: str) -> None:
    """Hover the badge: one tooltip with the text, and the badge's description is that text."""
    badge.hover()
    expect(page.get_by_role("tooltip")).to_have_text(text)
    expect(badge).to_have_accessible_description(text)


# A15.2
@pytest.mark.e2e
def test_e2e_kind_badge_on_hover(page: Page, live_server: str) -> None:
    _open(page, live_server)
    card = page.get_by_role("article", name="src/app/base.py")

    _explains(page, _badge(card, "new"), NEW_FILE)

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
    badge = _badge(page.get_by_role("article", name="src/app/__init__.py"), "changed")

    badge.focus()

    expect(page.get_by_role("tooltip")).to_have_text(CHANGED)
    page.keyboard.press("Escape")
    expect(page.get_by_role("tooltip")).to_have_count(0)
    expect(badge).to_be_focused()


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

    _badge(page.get_by_role("article", name="src/app/base.py"), "new").hover()

    tooltip = page.get_by_role("tooltip")
    expect(tooltip).to_be_visible()
    assert tooltip.evaluate("(node) => getComputedStyle(node).animationName") == animation
