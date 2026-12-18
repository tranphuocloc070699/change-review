"""M11 gate: syntax colors (PLAN section 7, M11).

Code on the cards and in chat answers gets the `--syn-*` colors of tokens.css (A11.1, A11.4), they follow the theme
(A11.2), and colored code is still text, never HTML (A11.3). Shiki ships inside the page: no outside request (A11.1).
"""

from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, Request, expect

from helpers import after_side_lines

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]

BASE_PY = '''"""One shape for a test we found."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TestCase:
    key: str  # "com.shop.UserTest#saves"
    name: str  # "saves"
'''

# The color a token of tokens.css turns into, as the browser computes it: "rgb(166, 38, 164)".
TOKEN_COLOR = """(name) => {
  const probe = document.createElement("span");
  probe.style.color = `var(${name})`;
  document.body.append(probe);
  const color = getComputedStyle(probe).color;
  probe.remove();
  return color;
}"""


def _color(word: Locator) -> str:
    return word.evaluate("(element) => getComputedStyle(element).color")


# A11.1
def test_e2e_file_card_code_colored(page: Page, live_server: str) -> None:
    origin = live_server.split("/?")[0]  # "http://127.0.0.1:53122"
    requested: list[str] = []

    def keep(request: Request) -> None:
        requested.append(request.url)

    page.on("request", keep)
    page.emulate_media(color_scheme="light")
    page.goto(live_server)

    code = page.get_by_role("article", name="src/app/base.py").get_by_role("group", name="Code")
    word = code.get_by_text("class", exact=True)
    expect(word).to_be_visible()

    expect(word).to_have_css("color", page.evaluate(TOKEN_COLOR, "--syn-keyword"))
    assert after_side_lines(code) == BASE_PY.splitlines()
    outside = [url for url in requested if not url.startswith(origin)]
    assert outside == []


# A11.2
def test_e2e_code_colors_follow_theme(page: Page, live_server: str) -> None:
    page.goto(live_server)
    code = page.get_by_role("article", name="src/app/base.py").get_by_role("group", name="Code")
    word = code.get_by_text("class", exact=True)
    expect(word).to_be_visible()
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitemradio", name="Theme: light").click()  # the page starts dark (M17)
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    light = page.evaluate(TOKEN_COLOR, "--syn-keyword")
    expect(word).to_have_css("color", light)

    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitemradio", name="Theme: dark").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")

    dark = page.evaluate(TOKEN_COLOR, "--syn-keyword")
    expect(word).to_have_css("color", dark)
    assert dark != light


# A11.3
def test_e2e_colored_code_is_text(page: Page, live_server: str, project: Path) -> None:
    line = 'x = "<img src=x onerror=window.__x=1>"'
    (project / "src/app/base.py").write_text(line + "\n")

    page.goto(live_server)

    card = page.get_by_role("article", name="src/app/base.py")
    code = card.get_by_role("group", name="Code")
    expect(code.get_by_text("<img", exact=False)).to_be_visible()
    expect(code).to_contain_text(line)
    expect(card.locator("img")).to_have_count(0)
    assert page.evaluate("window.__x") is None


# A11.4
def test_e2e_chat_code_colored(page: Page, live_server: str) -> None:
    page.emulate_media(color_scheme="light")
    page.goto(live_server)
    box = page.get_by_role("textbox", name="Message")
    box.fill("code-block")
    box.press("Enter")

    chat = page.get_by_role("complementary", name="Chat")
    # While the answer moves from the stream into the history, it can be on screen twice for a moment: take the last.
    word = chat.locator("pre code").get_by_text("def", exact=True).last
    expect(word).to_be_visible()

    expect(word).to_have_css("color", page.evaluate(TOKEN_COLOR, "--syn-keyword"))
