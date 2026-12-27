"""M9 gate: the follow-ups from the M3-M8 answers (PLAN section 7, M9).

Plex fonts ship in the page (A9.1); the last test run and Done are kept in review.json, so they survive a restart
(A9.2-A9.6). The pill text ("Copied to project") is checked by the changed A4.15, A4.18, A5.12, A5.13 and A8.13.
"""

import pytest
from playwright.sync_api import Page, Request, expect

from change_review.actions.templates import read_template
from change_review.core.models import review_schema

pytestmark = pytest.mark.ai_generated


# Every face of these families that the page uses, loaded or not. A Plex installed on this computer is not in
# document.fonts (only @font-face rules are), so this list is empty until the page ships the fonts.
LOADED_FAMILIES = """async () => {
  await document.fonts.ready;
  const loaded = [];
  for (const face of document.fonts) {
    if (face.status === "loaded") {
      loaded.push(face.family.replaceAll('"', ""));
    }
  }
  return loaded;
}"""


# A9.1
@pytest.mark.e2e
def test_e2e_plex_fonts_bundled(page: Page, live_server: str) -> None:
    origin = live_server.split("/?")[0]  # "http://127.0.0.1:53122"
    requested: list[str] = []

    def keep(request: Request) -> None:
        requested.append(request.url)

    page.on("request", keep)

    page.goto(live_server)
    expect(page.get_by_role("article", name="src/app/base.py").get_by_role("group", name="Code")).to_be_visible()
    families = page.evaluate(LOADED_FAMILIES)

    assert "IBM Plex Sans" in families
    assert "IBM Plex Mono" in families
    outside = [url for url in requested if not url.startswith(origin)]
    assert outside == []


# A9.6
def test_schema_and_rules_have_no_page_fields() -> None:
    properties = review_schema()["properties"]
    rules = read_template("agents_block.md")

    assert isinstance(properties, dict)
    assert sorted(properties) == ["change", "flows", "line_notes", "questions", "title", "version"]  # M38: flows
    assert "`last_run`" not in rules
    assert "`done`" not in rules
    assert "change-review check NNN" in rules
