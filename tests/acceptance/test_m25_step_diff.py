"""M25 gate: the page never scrolls away, and a file card shows the diff with its line notes (PLAN section 7, M25).

The file card's rows come from the file view's answer (`GET /api/files/content`), drawn by the same `DiffLines`.
"""

import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]

# Every element that reaches past the window's bottom, as "TAG class bottom": the page would scroll to show it.
PAST_THE_WINDOW = """() => {
  const past = [];
  for (const el of document.querySelectorAll("body *")) {
    const bottom = el.getBoundingClientRect().bottom;
    if (bottom > window.innerHeight + 1) past.push(`${el.tagName} ${el.className} ${bottom}`);
  }
  return past;
}"""


# A25.1 (user, 2026-12-11): scrolling the questions left a strip at the top, black below
def test_e2e_page_never_scrolls(page: Page, live_server: str) -> None:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(live_server)
    page.get_by_role("tab", name="Questions").click()
    questions = page.get_by_role("region", name="Questions")
    expect(questions.get_by_role("article")).to_have_count(6)
    page.evaluate("() => Promise.all(document.getAnimations().map((animation) => animation.finished))")
    box = questions.bounding_box()
    assert box is not None

    page.mouse.move(box["x"] + 40, box["y"] + 40)
    for _ in range(20):  # past the questions' end: the wheel would go on to the page
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(30)

    assert questions.evaluate("(el) => el.scrollTop > 0")  # the questions did scroll
    sizes = page.evaluate("() => [document.documentElement.scrollHeight, window.innerHeight, window.scrollY]")
    assert page.evaluate(PAST_THE_WINDOW) == []
    assert sizes[0] <= sizes[1]  # the page is no taller than the window ...
    assert sizes[2] == 0  # ... so it never scrolls away


# A25.2: the card shows what the change does to the file, not only the file as it is now
def test_e2e_file_card_shows_diff(page: Page, live_server: str) -> None:
    page.goto(live_server)

    init = page.get_by_role("article", name="src/app/__init__.py")
    code = init.get_by_role("group", name="Code")
    expect(code).to_contain_text("ADAPTERS = []")  # the line at HEAD, a "-" row
    expect(code).to_contain_text("ADAPTERS = [MavenAdapter]")
    expect(code.locator("[data-sign='-']")).to_have_count(1)
    expect(code.locator("[data-sign='+']")).to_have_count(3)
    expect(init.get_by_text("+3", exact=True)).to_be_visible()
    expect(init.get_by_text("\u22121", exact=True)).to_be_visible()  # "-1" with the page's minus sign, U+2212
    base = page.get_by_role("article", name="src/app/base.py").get_by_role("group", name="Code")
    expect(base.locator("[data-sign='+']").first).to_be_visible()  # a new file: every row is added
    assert base.locator("[data-sign=' ']").count() == 0
    assert base.locator("[data-sign='-']").count() == 0


# A25.3: the file view's dots and notes, inside the card
def test_e2e_file_card_line_notes(page: Page, live_server: str) -> None:
    page.goto(live_server)
    maven = page.get_by_role("article", name="src/app/maven.py")
    dot = maven.get_by_role("button", name="Explain line 13")
    note = page.get_by_role("tooltip").filter(has_text="path.stem")

    expect(maven.get_by_role("button", name=re.compile(r"^Explain line \d+$"))).to_have_count(6)
    expect(note).to_be_hidden()
    dot.hover()

    expect(note).to_be_visible()
    page.keyboard.press("Escape")
    expect(note).to_be_hidden()


# A25.4: the fold still slides: the code rises in when shown again
def test_e2e_file_card_fold_keeps_motion(page: Page, live_server: str) -> None:
    page.goto(live_server)
    card = page.get_by_role("article", name="src/app/maven.py")
    expect(card.get_by_role("group", name="Code")).to_be_visible()

    card.get_by_role("button", name="Hide code").click()
    expect(card.get_by_role("group", name="Code")).to_have_count(0)
    card.get_by_role("button", name="Show code").click()

    code = card.get_by_role("group", name="Code")
    expect(code).to_be_visible()
    rises = code.evaluate(
        "(el) => el.closest('[data-reveal]') !== null && "
        "getComputedStyle(el.closest('[data-reveal]')).animationName.includes('rise')"
    )
    assert rises
