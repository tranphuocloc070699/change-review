"""M29 gate: the agent writes the notes on demand for a change that has none (PLAN section 7, M29).

The fake agent (tests/fixtures/fake_agent.py) answers the notes prompt; its mode is in `.change-review/fake-notes`:
good, bad-once, bad, slow. A29.1-A29.5 go through the API; A29.6 clicks in a real browser.
"""

import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.sources import open_commit, open_work
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from helpers import NOTES, TOKEN, commit_all, git, login, run_cli

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

REVIEW = f"{NOTES}/004-maven-tests.review.json"


def _client(context: object) -> TestClient:
    client = TestClient(create_app(AppDeps(context=context, token=TOKEN)), base_url="http://127.0.0.1")  # type: ignore[arg-type]
    login(client)
    return client


def _mode(project: Path, mode: str) -> None:
    """Tell the fake agent how to answer the notes prompt."""
    (project / ".change-review").mkdir(exist_ok=True)
    (project / ".change-review/fake-notes").write_text(mode)


def _wait(client: TestClient, seconds: float = 15) -> dict[str, Any]:
    """GET /api/notes until the job is no longer running; its last answer."""
    deadline = time.monotonic() + seconds
    while True:
        job = client.get("/api/notes").json()
        if not job["running"]:
            return job
        assert time.monotonic() < deadline, f"still writing after {seconds} s: {job}"
        time.sleep(0.1)


def _no_review_file(project: Path) -> None:
    (project / REVIEW).unlink()


# A29.1
def test_notes_written_for_change_without_notes(project: Path) -> None:
    _no_review_file(project)
    client = _client(open_work(project).context)
    status_before = git(project, "status", "--porcelain")

    started = client.post("/api/notes")
    job = _wait(client)

    assert started.status_code == 202
    assert job["error"] is None
    view = client.get("/api/review").json()
    assert view["title"] == "Notes by the fake agent"
    assert view["notes"] == "agent"
    assert view["notes_stale"] is False
    first = view["files"][0]["path"]
    notes = client.get("/api/files/content", params={"path": first}).json()["line_notes"]
    assert [note["line"] for note in notes] == [1]
    assert len(client.get("/api/questions").json()) == 1
    written = json.loads((project / ".change-review/notes/work-all.review.json").read_text())
    assert written["for"].count("..") == 1
    assert git(project, "status", "--porcelain") == status_before


# A29.2
def test_bad_answer_is_asked_again_once(project: Path) -> None:
    _no_review_file(project)
    client = _client(open_work(project).context)

    _mode(project, "bad-once")
    client.post("/api/notes")
    fixed = _wait(client)
    _mode(project, "bad")
    (project / ".change-review/notes/work-all.review.json").unlink()
    client.post("/api/notes")
    failed = _wait(client)

    assert fixed["error"] is None
    assert any("asking once more" in line for line in fixed["lines"])
    assert "past the end" in failed["error"]
    assert not (project / ".change-review/notes/work-all.review.json").exists()


# A29.3
def test_one_job_at_a_time_and_stop(project: Path) -> None:
    _no_review_file(project)
    _mode(project, "slow")
    client = _client(open_work(project).context)

    first = client.post("/api/notes")
    second = client.post("/api/notes")
    time.sleep(0.5)
    stopped = client.delete("/api/notes")
    job = _wait(client, seconds=3)

    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["detail"] == "Notes are being written."
    assert stopped.status_code == 200
    assert job["error"] == "Stopped."
    assert not (project / ".change-review/notes/work-all.review.json").exists()


# A29.9
def test_stop_a_quiet_agent(project: Path) -> None:
    _no_review_file(project)
    _mode(project, "quiet")
    client = _client(open_work(project).context)

    client.post("/api/notes")
    time.sleep(0.5)
    asked_at = time.monotonic()
    client.delete("/api/notes")
    job = _wait(client, seconds=3)

    assert job["error"] == "Stopped."
    assert time.monotonic() - asked_at < 2


# A29.4
def test_notes_for_a_commit(project: Path) -> None:
    _no_review_file(project)
    commit = commit_all(project, "Add MavenAdapter")
    session = open_commit(project, "HEAD")
    client = _client(session.context)

    client.post("/api/notes")
    job = _wait(client)

    assert job["error"] is None
    assert (project / f".change-review/notes/commit-{commit[:7]}.review.json").is_file()
    assert client.get("/api/review").json()["title"] == "Notes by the fake agent"
    assert git(session.context.after, "status", "--porcelain") == ""


# A29.5
def test_old_notes_are_stale(project: Path) -> None:
    _no_review_file(project)
    client = _client(open_work(project).context)
    client.post("/api/notes")
    _wait(client)

    (project / "src/app/maven.py").write_text("# the agent goes on\n")
    view = client.get("/api/review").json()

    assert view["notes"] == "agent"
    assert view["notes_stale"] is True


# A29.6
@e2e
def test_e2e_write_notes_button(page: Page, live_server: str, project: Path) -> None:
    _no_review_file(project)
    _mode(project, "slow-short")
    page.goto(live_server)
    button = page.get_by_role("button", name="Write notes with the agent")
    expect(button).to_be_visible()

    button.click()

    expect(page.get_by_role("log", name="Agent output")).to_contain_text("thinking", timeout=5000)
    expect(page.get_by_role("heading", name="Notes by the fake agent")).to_be_visible(timeout=10000)
    expect(button).to_have_count(0)


# A29.7
def test_notes_command(project: Path) -> None:
    has_review = run_cli(project, ["notes"])
    _no_review_file(project)

    done = run_cli(project, ["notes"])

    assert has_review.returncode == 1
    assert "has a review file" in has_review.stderr
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Reading the diff…" in done.stdout
    assert done.stdout.strip().splitlines()[-1] == "wrote .change-review/notes/work-all.review.json"
    assert (project / ".change-review/notes/work-all.review.json").is_file()


# A29.8
def test_notes_command_for_a_photo(project: Path) -> None:
    assert run_cli(project, ["check", "004"]).returncode == 0
    _no_review_file(project)  # the folder moved on; photo 004 still has its review file
    (project / "src/app/later.py").write_text("LATER = 1\n")

    photo = run_cli(project, ["notes", "004"])
    unknown = run_cli(project, ["notes", "009"])

    assert photo.returncode == 1
    assert "has a review file" in photo.stderr
    assert unknown.returncode == 1
    assert "No choice '009'" in unknown.stderr
