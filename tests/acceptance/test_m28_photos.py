"""M28 gate: each checked change is kept as a photo, a commit on no branch (PLAN section 7, M28).

The `project` fixture is a repo whose HEAD is the sample project, with change 004 written on top and not committed.
A passing `change-review check` takes a photo; the page lists the photos as choices. A28.1-A28.7 go through the CLI,
the API and the watcher; A28.8 clicks in a real browser.
"""

import asyncio
import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.events import EventHub, HubEvent, watch_review_files
from change_review.actions.sources import open_work
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from helpers import NOTES, TOKEN, commit_all, git, login, review_json, run_async, run_cli

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

REVIEW = f"{NOTES}/004-maven-tests.review.json"
CHANGED = ["src/app/__init__.py", "src/app/base.py", "src/app/maven.py", "tests/test_maven.py"]


def _client(project: Path) -> TestClient:
    client = TestClient(
        create_app(AppDeps(context=open_work(project).context, token=TOKEN)), base_url="http://127.0.0.1"
    )
    login(client)
    return client


def _photo(project: Path, number: str) -> str:
    """The commit `refs/change-review/<number>` points at; fails the test when there is none."""
    return git(project, "rev-parse", "--verify", f"refs/change-review/{number}").strip()


def _has_photo(project: Path, number: str) -> bool:
    return f"refs/change-review/{number}" in git(project, "for-each-ref", "--format=%(refname)", "refs/change-review/")


def _check(project: Path, number: str) -> str:
    done = run_cli(project, ["check", number])
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _add_change_005(project: Path) -> None:
    """A second change on top of 004: one new file and its review file."""
    (project / "src/app/later.py").write_text("LATER = 1\n")
    (project / NOTES / "005-later.review.json").write_text(review_json(change="005", title="Add later"))


def _paths(client: TestClient) -> list[str]:
    return sorted(card["path"] for card in client.get("/api/review").json()["files"])


# A28.1
def test_check_takes_photo(project: Path) -> None:
    index_before = (project / ".git/index").read_bytes()
    status_before = git(project, "status", "--porcelain")

    output = _check(project, "004")

    assert output.strip().splitlines()[-1].endswith("photo 004")
    photo = _photo(project, "004")
    assert git(project, "rev-parse", f"{photo}^").strip() == git(project, "rev-parse", "HEAD").strip()
    assert "src/app/base.py" in git(project, "ls-tree", "-r", "--name-only", photo).split()
    assert (project / ".git/index").read_bytes() == index_before
    assert git(project, "status", "--porcelain") == status_before


# A28.2
def test_failed_check_takes_no_photo(project: Path) -> None:
    review = json.loads((project / REVIEW).read_text())
    review["line_notes"].append({"file": "src/app/maven.py", "line": 999, "note": "past the end"})
    (project / REVIEW).write_text(json.dumps(review))

    done = run_cli(project, ["check", "004"])

    assert done.returncode == 1
    assert not _has_photo(project, "004")


# A28.3
def test_picks_after_two_photos(project: Path) -> None:
    _check(project, "004")
    _add_change_005(project)
    _check(project, "005")
    (project / "src/app/maven.py").write_text("# the agent goes on\n")

    picks = _client(project).get("/api/picks").json()

    assert [pick["id"] for pick in picks["picks"]] == ["new", "005", "004", "all"]
    assert picks["current"] == "005"
    assert [pick["label"] for pick in picks["picks"]] == [
        "Unchecked",
        "005 · Add later",
        "004 · Find a Maven project's tests",
        "All my changes",
    ]


# A28.4
def test_pick_shows_one_change(project: Path) -> None:
    _check(project, "004")
    _add_change_005(project)
    _check(project, "005")
    client = _client(project)

    picked = client.put("/api/pick", json={"id": "005"})
    view = client.get("/api/review").json()
    client.put("/api/pick", json={"id": "all"})
    everything = _paths(client)
    client.put("/api/pick", json={"id": "004"})
    change_004 = _paths(client)
    client.put("/api/pick", json={"id": "005"})
    (project / "src/app/later.py").unlink()
    later = client.get("/api/files/content", params={"path": "src/app/later.py"}).json()

    assert picked.status_code == 200
    assert picked.json()["current"] == "005"
    assert [card["path"] for card in view["files"]] == ["src/app/later.py"]
    assert view["title"] == "Add later"
    assert everything == sorted([*CHANGED, "src/app/later.py"])
    assert change_004 == CHANGED
    assert later["kind"] == "new"
    assert [line["text"] for line in later["lines"]] == ["LATER = 1"]
    assert client.put("/api/pick", json={"id": "nope"}).status_code == 404


# A28.5
def test_untracked_file_in_photo_is_not_new(project: Path) -> None:
    _check(project, "004")
    client = _client(project)

    before = [pick["id"] for pick in client.get("/api/picks").json()["picks"]]
    (project / "src/app/maven.py").write_text("# the agent goes on\n")
    after = [pick["id"] for pick in client.get("/api/picks").json()["picks"]]
    client.put("/api/pick", json={"id": "new"})

    assert before == ["004", "all"]
    assert after == ["new", "004", "all"]
    assert _paths(client) == ["src/app/maven.py"]


# A28.6
def test_old_photos_are_dropped(project: Path) -> None:
    _check(project, "004")
    commit_all(project, "Add MavenAdapter")
    (project / "src/app/maven.py").write_text("# next change\n")

    open_work(project)

    assert not _has_photo(project, "004")


# A28.7
def test_watcher_announces_photo(project: Path) -> None:
    events = _events_during(project, _checker(project))

    assert ("004", "photo") in _announced(events)
    assert "review-changed" in [event.name for event in events]


# A28.8
@e2e
def test_e2e_picker(page: Page, live_server: str, project: Path) -> None:
    page.goto(live_server)
    expect(page.get_by_role("article", name="src/app/maven.py")).to_be_visible()
    page.wait_for_timeout(500)  # the event stream connects
    picker = page.get_by_role("combobox", name="Change")
    expect(picker).to_have_count(0)

    _check(project, "004")

    expect(picker).to_be_visible(timeout=5000)
    expect(page.get_by_role("status", name="Changed on disk")).to_have_text(re.compile(r"photo 004 taken"))
    picker.click()  # M32: the picker is a button and a listbox, not a <select>
    expect(page.get_by_role("option", name="004 · Find a Maven project's tests")).to_have_count(1)
    page.keyboard.press("Escape")
    _add_change_005(project)
    _check(project, "005")
    expect(page.get_by_role("status", name="Changed on disk")).to_have_text(re.compile(r"photo 005 taken"))
    picker.click()
    page.get_by_role("option", name="005 · Add later").click()
    expect(page.get_by_role("article")).to_have_count(1)
    expect(page.get_by_role("article", name="src/app/later.py")).to_be_visible()
    picker.click()
    page.get_by_role("option", name="All my changes").click()
    expect(page.get_by_role("article")).to_have_count(5)


# A28.9
def test_off_all_drops_photos(project: Path) -> None:
    _check(project, "004")
    git(project, "rev-parse", "--verify", "refs/change-review/004")

    done = run_cli(project, ["off", "--all", "--yes"])

    assert done.returncode == 0, done.stderr
    assert "deleted 1 photo (refs/change-review/)" in done.stdout
    assert not _has_photo(project, "004")
    assert not (project / ".change-review").exists()


def _checker(project: Path) -> Callable[[], None]:
    def check() -> None:
        _check(project, "004")

    return check


def _events_during(project: Path, action: Callable[[], None]) -> list[HubEvent]:
    """Every event the watcher sends while `action` runs, and 1.5 s after it."""

    async def scenario() -> list[HubEvent]:
        context = open_work(project).context
        hub = EventHub()
        hub.start(asyncio.get_running_loop())
        queue = hub.subscribe()
        stop = asyncio.Event()
        watcher = asyncio.create_task(watch_review_files(context, hub, stop))
        await asyncio.sleep(0.4)  # let watchfiles start watching

        await asyncio.to_thread(action)
        await asyncio.sleep(1.5)

        stop.set()
        await watcher
        events: list[HubEvent] = []
        while not queue.empty():
            events.append(queue.get_nowait())
        return events

    return run_async(scenario())


def _announced(events: list[HubEvent]) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for event in events:
        if event.name == "files-changed":
            for change in json.loads(event.data)["changes"]:
                found.append((change["path"], change["kind"]))
    return found
