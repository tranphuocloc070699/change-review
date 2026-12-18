"""M30 gate: hide the side panels so the code gets the width (PLAN section 7, M30).

`[` hides or shows Project files, `]` the chat, `\\` both; the header button does what `\\` does. A hidden panel
leaves a thin strip that brings it back, and the browser remembers what you hid. All browser tests.
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]

CARD = "src/app/base.py"  # a card of change 004: the code whose width we measure


def _open(page: Page, live_server: str) -> None:
    page.goto(live_server)
    expect(page.get_by_role("article", name=CARD)).to_be_visible()


def _code_width(page: Page) -> float:
    box = page.get_by_role("article", name=CARD).bounding_box()
    assert box is not None
    return box["width"]


# A30.1
def test_e2e_hide_panels_with_keys(page: Page, live_server: str) -> None:
    _open(page, live_server)
    before = _code_width(page)

    page.keyboard.press("[")
    expect(page.get_by_role("navigation", name="Project files")).to_be_hidden()
    page.keyboard.press("]")
    expect(page.get_by_role("complementary", name="Chat")).to_be_hidden()
    wider = _code_width(page)
    page.keyboard.press("[")
    page.keyboard.press("]")

    assert wider > before
    expect(page.get_by_role("navigation", name="Project files")).to_be_visible()
    expect(page.get_by_role("complementary", name="Chat")).to_be_visible()


# A30.2
def test_e2e_keys_ignored_while_typing(page: Page, live_server: str) -> None:
    _open(page, live_server)
    message = page.get_by_role("textbox", name="Message")

    message.click()
    page.keyboard.press("[")

    expect(message).to_have_value("[")
    expect(page.get_by_role("navigation", name="Project files")).to_be_visible()


# A30.3
def test_e2e_hide_both_button_remembered(page: Page, live_server: str) -> None:
    _open(page, live_server)

    page.get_by_role("button", name="Hide side panels").click()
    expect(page.get_by_role("navigation", name="Project files")).to_be_hidden()
    expect(page.get_by_role("complementary", name="Chat")).to_be_hidden()
    page.reload()
    expect(page.get_by_role("article", name=CARD)).to_be_visible()
    expect(page.get_by_role("navigation", name="Project files")).to_be_hidden()
    expect(page.get_by_role("complementary", name="Chat")).to_be_hidden()
    expect(page.get_by_role("button", name="Show side panels")).to_be_visible()
    page.get_by_role("button", name="Show Project files").click()

    expect(page.get_by_role("navigation", name="Project files")).to_be_visible()
    expect(page.get_by_role("complementary", name="Chat")).to_be_hidden()
