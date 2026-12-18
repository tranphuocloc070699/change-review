"""M10 gate: the theme switch (PLAN section 7, M10).

The page is dark until you pick (A10.4, M17); `Theme: system` follows the system (A10.1, A10.3), and the ⋮ menu can
pin light or dark; the choice is kept in the browser, so a reload keeps it (A10.2).
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]


def _wait_for_page(page: Page) -> None:
    expect(page.get_by_role("article", name="src/app/base.py")).to_be_visible()


def _pick(page: Page, choice: str) -> None:
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitemradio", name=f"Theme: {choice}").click()


# A10.1
def test_e2e_theme_follows_system(page: Page, live_server: str) -> None:
    page.emulate_media(color_scheme="dark")
    page.goto(live_server)
    _wait_for_page(page)
    _pick(page, "system")

    dark = page.locator("html").get_attribute("data-theme")
    page.emulate_media(color_scheme="light")
    page.reload()
    _wait_for_page(page)
    light = page.locator("html").get_attribute("data-theme")

    assert dark == "dark"
    assert light == "light"


# A10.2
def test_e2e_theme_switch_remembered(page: Page, live_server: str) -> None:
    page.emulate_media(color_scheme="dark")
    page.goto(live_server)
    _wait_for_page(page)

    _pick(page, "light")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.reload()
    _wait_for_page(page)

    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.get_by_role("button", name="More actions").click()
    expect(page.get_by_role("menuitemradio", name="Theme: light")).to_have_attribute("aria-checked", "true")
    expect(page.get_by_role("menuitemradio", name="Theme: dark")).to_have_attribute("aria-checked", "false")


# A10.3
def test_e2e_theme_system_live(page: Page, live_server: str) -> None:
    page.emulate_media(color_scheme="light")
    page.goto(live_server)
    _wait_for_page(page)
    _pick(page, "system")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")

    page.emulate_media(color_scheme="dark")

    expect(page.locator("html")).to_have_attribute("data-theme", "dark")


# A10.4
def test_e2e_theme_dark_by_default(page: Page, live_server: str) -> None:
    page.emulate_media(color_scheme="light")
    page.goto(live_server)
    _wait_for_page(page)

    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.get_by_role("button", name="More actions").click()
    expect(page.get_by_role("menuitemradio", name="Theme: dark")).to_have_attribute("aria-checked", "true")
