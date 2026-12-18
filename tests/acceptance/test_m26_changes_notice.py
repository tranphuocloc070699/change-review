"""M26 gate: the page says what changed on disk, and when (PLAN section 7, M26; M27: from git).

The watcher announces edits of the change's files and of its review file as `files-changed`, a file the agent adds
later too; caches, `.change-review/` and ignored folders stay quiet.
"""

import asyncio
import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page, expect

from change_review.actions.events import EventHub, HubEvent, watch_review_files
from change_review.actions.review_context import ReviewContext
from change_review.actions.sources import open_work
from helpers import NOTES, login, run_async

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

REVIEW = f"{NOTES}/004-maven-tests.review.json"
CLOCK = r"\d\d:\d\d:\d\d"  # "10:42:15", local time


# A26.1: an agent rewrote a file of the change
def test_outside_edit_is_announced(project: Path) -> None:
    def edit(context: ReviewContext) -> None:
        (context.project / "src/app/maven.py").write_text("# the agent's new version\n")

    events = _events_during(project, edit)

    assert "review-changed" in _names(events)
    assert _announced(events) == [("src/app/maven.py", "file")]


# A26.2: a file the agent adds later, and the review file
def test_new_file_and_review_are_announced(project: Path) -> None:
    def add_file(context: ReviewContext) -> None:
        (context.project / "src/app/gradle.py").write_text("class GradleAdapter: ...\n")

    def edit_review(context: ReviewContext) -> None:
        path = context.project / REVIEW
        review = json.loads(path.read_text())
        review["title"] = "A new title from the agent"
        path.write_text(json.dumps(review, indent=2))

    added = _announced(_events_during(project, add_file))
    review = _announced(_events_during(project, edit_review))

    assert added == [("src/app/gradle.py", "file")]
    assert review == [(REVIEW, "review")]


# A26.3: our own folder, caches and ignored folders are no change
def test_state_and_caches_are_quiet(project: Path) -> None:
    def noise(context: ReviewContext) -> None:
        (context.project / ".change-review/answers").mkdir(parents=True, exist_ok=True)
        (context.project / ".change-review/answers/work-004.json").write_text("{}")
        (context.project / "src/app/__pycache__").mkdir()
        (context.project / "src/app/__pycache__/maven.cpython-312.pyc").write_bytes(b"\x00")
        (context.project / "node_modules").mkdir()
        (context.project / "node_modules/x.js").write_text("x")

    events = _events_during(project, noise)

    assert "files-changed" not in _names(events)


# A26.4: the server keeps the last 10, so a page that reloads still has them
def test_changes_route_keeps_last_ten(client: TestClient) -> None:
    login(client)
    assert client.get("/api/changes").json() == {"changes": []}
    hub: EventHub = client.app.state.deps.events  # type: ignore[attr-defined]

    for number in range(12):
        hub.announce([(f"src/app/file{number}.py", "file")])
    answer = client.get("/api/changes")

    assert answer.status_code == 200
    changes = answer.json()["changes"]
    assert len(changes) == 10
    assert [change["path"] for change in changes[:2]] == ["src/app/file11.py", "src/app/file10.py"]
    assert changes[-1]["path"] == "src/app/file2.py"
    assert changes[0]["kind"] == "file"
    assert changes[0]["id"] > changes[1]["id"]


# A26.5: the one-line notice under the header, and the file's row lights up
@e2e
def test_e2e_notice_after_outside_edit(page: Page, live_server: str, project: Path) -> None:
    _open(page, live_server)
    notice = page.get_by_role("status", name="Changed on disk")
    files = page.get_by_role("navigation", name="Project files")
    files.get_by_role("button", name="src", exact=True).click()
    files.get_by_role("button", name="app", exact=True).click()
    row = files.get_by_role("button", name="maven.py")
    expect(notice).to_be_hidden()

    (project / "src/app/maven.py").write_text("# the agent's new version\n")

    expect(notice).to_be_visible(timeout=3000)
    expect(notice).to_have_text(re.compile(rf"Updated {CLOCK} · maven\.py \(your file\)"))
    expect(row).to_have_attribute("data-changed", "true")
    expect(notice).to_be_hidden(timeout=9000)  # ~6 s, then it slides shut
    expect(row).not_to_have_attribute("data-changed", "true")


# A26.6: several files in one burst, the list of the last changes, and a reload
@e2e
def test_e2e_what_changed_list(page: Page, live_server: str, project: Path) -> None:
    _open(page, live_server)
    notice = page.get_by_role("status", name="Changed on disk")
    recent = page.get_by_role("list", name="Recent changes")

    (project / "src/app/maven.py").write_text("# the agent's new version\n")
    (project / "src/app/__init__.py").write_text("# typed by hand\n")

    expect(notice).to_have_text(re.compile(rf"Updated {CLOCK} · 2 files"), timeout=3000)
    page.get_by_role("button", name="What changed").click()
    expect(recent).to_be_visible()
    expect(recent.get_by_role("listitem")).to_have_count(2)
    expect(recent.get_by_role("listitem").filter(has_text="src/app/maven.py")).to_have_text(
        re.compile(rf"{CLOCK}.*your file")
    )
    expect(recent.get_by_role("listitem").filter(has_text="src/app/__init__.py")).to_contain_text("your file")
    page.keyboard.press("Escape")
    expect(recent).to_be_hidden()

    page.reload()
    expect(page.get_by_role("article", name="src/app/maven.py")).to_be_visible()

    expect(notice).to_be_hidden()  # old news: no notice after a reload
    page.get_by_role("button", name="What changed").click()
    expect(recent.get_by_role("listitem")).to_have_count(2)


# A26.8: the notice slides open by height; with reduced motion it just shows
@e2e
@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_e2e_notice_motion(browser: Browser, live_server: str, project: Path, motion: str) -> None:
    context = browser.new_context(reduced_motion=motion)  # type: ignore[arg-type]
    page = context.new_page()
    _open(page, live_server)
    notice = page.get_by_role("status", name="Changed on disk")
    # The box that grows is the notice's parent (ui/Grow.tsx).
    grows = notice.locator("xpath=..")

    (project / "src/app/maven.py").write_text("# the agent's new version\n")

    expect(notice).to_be_visible(timeout=3000)
    moves = grows.evaluate("(el) => [getComputedStyle(el).transitionProperty, getComputedStyle(el).transitionDuration]")
    context.close()
    if motion == "reduce":
        assert moves[1].split(",")[0].strip() == "0s"
    else:
        assert "grid-template-rows" in moves[0]
        assert moves[1].split(",")[0].strip() == "0.3s"


def _open(page: Page, live_server: str) -> None:
    """Open the page and give its event stream a moment to connect."""
    page.goto(live_server)
    expect(page.get_by_role("article", name="src/app/maven.py")).to_be_visible()
    page.wait_for_timeout(500)


def _events_during(project: Path, action: Callable[[ReviewContext], None]) -> list[HubEvent]:
    """Every event the watcher sends while `action` runs, and 1.5 s after it."""

    async def scenario() -> list[HubEvent]:
        context = open_work(project).context
        hub = EventHub()
        hub.start(asyncio.get_running_loop())
        queue = hub.subscribe()
        stop = asyncio.Event()
        watcher = asyncio.create_task(watch_review_files(context, hub, stop))
        await asyncio.sleep(0.4)  # let watchfiles start watching

        await asyncio.to_thread(action, context)
        await asyncio.sleep(1.5)

        stop.set()
        await watcher
        events: list[HubEvent] = []
        while not queue.empty():
            events.append(queue.get_nowait())
        return events

    return run_async(scenario())


def _names(events: list[HubEvent]) -> list[str]:
    return [event.name for event in events]


def _announced(events: list[HubEvent]) -> list[tuple[str, str]]:
    """The (path, kind) of every `files-changed` event: [("src/app/maven.py", "file")]."""
    found: list[tuple[str, str]] = []
    for event in events:
        if event.name != "files-changed":
            continue
        for change in json.loads(event.data)["changes"]:
            found.append((change["path"], change["kind"]))
    return found
