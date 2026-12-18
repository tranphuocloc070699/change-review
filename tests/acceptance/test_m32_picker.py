"""M32 gate: the change picker as a version rail, in the page's style (PLAN section 7, M32).

The `project` fixture is a repo whose HEAD is the sample project, with change 004 written on top and not committed.
`check 004` and `check 005` take two photos (PLAN says 001 and 002: the fixture's change is 004). All browser tests.
"""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from helpers import NOTES, review_json, run_cli

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]

CHANGED_004 = 4  # the cards of change 004: src/app/__init__.py, base.py, maven.py, tests/test_maven.py


def _check(project: Path, number: str) -> None:
    done = run_cli(project, ["check", number])
    assert done.returncode == 0, done.stdout + done.stderr


def _two_photos(project: Path) -> None:
    """Photo 004, then change 005 (one new file and its review file) and photo 005."""
    _check(project, "004")
    (project / "src/app/later.py").write_text("LATER = 1\n")
    (project / NOTES / "005-later.review.json").write_text(review_json(change="005", title="Add later"))
    _check(project, "005")


def _open(page: Page, live_server: str) -> None:
    page.goto(live_server)
    expect(page.get_by_role("combobox", name="Change")).to_be_visible()


def _pick(page: Page, name: str) -> None:
    page.get_by_role("combobox", name="Change").click()
    page.get_by_role("option", name=name).click()
    expect(page.get_by_role("listbox", name="Change")).to_be_hidden()


# A32.1
def test_e2e_picker_rail_and_words(page: Page, live_server: str, project: Path) -> None:
    _two_photos(project)
    (project / "src/app/maven.py").write_text("# the agent goes on\n")
    _open(page, live_server)

    page.get_by_role("combobox", name="Change").click()
    options = page.get_by_role("listbox", name="Change").get_by_role("option")

    expect(options).to_have_count(4)
    names = ["Unchecked", "005 · Add later", "004 · Find a Maven project's tests", "All my changes"]
    for index, name in enumerate(names):
        expect(options.nth(index)).to_have_accessible_name(name)
    expect(options.nth(0)).to_contain_text("changed after photo 005")
    expect(options.nth(3)).to_contain_text("everything since your last commit")
    expect(page.get_by_text(re.compile("HEAD"))).to_have_count(0)


# A32.2
def test_e2e_picker_keyboard(page: Page, live_server: str, project: Path) -> None:
    _two_photos(project)
    _open(page, live_server)
    _pick(page, "005 · Add later")
    expect(page.get_by_role("article")).to_have_count(1)
    picker = page.get_by_role("combobox", name="Change")

    picker.focus()
    page.keyboard.press("ArrowDown")  # opens on the row in use: 005
    page.keyboard.press("ArrowDown")  # 004
    page.keyboard.press("Enter")

    expect(page.get_by_role("article")).to_have_count(CHANGED_004)
    expect(page.get_by_role("article", name="src/app/maven.py")).to_be_visible()
    page.keyboard.press("ArrowDown")
    expect(page.get_by_role("listbox", name="Change")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("listbox", name="Change")).to_be_hidden()
    expect(picker).to_be_focused()


# A32.3
def test_e2e_header_number_once(page: Page, live_server: str, project: Path) -> None:
    _check(project, "004")
    _open(page, live_server)

    _pick(page, "004 · Find a Maven project's tests")

    expect(page.get_by_role("img", name="Showing 004")).to_have_text("004")
    # visible: the closed "What changed" list also holds "004" ("photo taken"), out of sight
    expect(page.get_by_text("004", exact=True).filter(visible=True)).to_have_count(1)
    expect(page.get_by_text(re.compile("Change 004"))).to_have_count(0)


# A32.4
def test_e2e_what_changed_only_after_a_change(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    expect(page.get_by_role("article", name="src/app/maven.py")).to_be_visible()
    page.wait_for_timeout(500)  # the event stream connects
    what_changed = page.get_by_role("button", name="What changed")

    expect(what_changed).to_have_count(0)
    (project / "src/app/maven.py").write_text("# the agent's new version\n")

    expect(what_changed).to_be_visible(timeout=3000)


# A32.5
def test_e2e_avatar_keeps_the_title_still(page: Page, live_server: str, project: Path) -> None:
    _two_photos(project)
    (project / "src/app/maven.py").write_text("# the agent goes on\n")
    _open(page, live_server)
    title = page.get_by_role("heading", level=1)
    lefts: list[float] = []

    for name, avatar in [
        ("Unchecked", "Showing Unchecked"),
        ("005 · Add later", "Showing 005"),
        ("All my changes", "Showing All my changes"),
    ]:
        _pick(page, name)
        expect(page.get_by_role("img", name=avatar)).to_be_visible()
        page.wait_for_timeout(400)  # the title's fade ends
        box = title.bounding_box()
        assert box is not None
        lefts.append(box["x"])

    assert lefts[0] == lefts[1] == lefts[2]
    expect(page.get_by_role("img", name="Showing 005")).to_have_count(0)
