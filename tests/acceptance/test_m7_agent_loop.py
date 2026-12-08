"""M7 gate: Done sends the report to the waiting agent; status, check, schema, init (PLAN section 7, M7)."""

import json
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.core.models import Edit, Review
from change_review.core.report import build_report
from change_review.core.run_summary import RunResult
from helpers import NOTES, first_line, login, run_cli

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"
AI_DIR = "docs/project-files"
REPO = Path(__file__).parents[2]

REPORT = """change 004: 1 accepted, 1 typed, 1 rejected, 0 open; tests: 2 accepted, 1 rejected, 0 open
changed in the project: src/app/base.py, src/app/maven.py, tests/test_maven.py
edited in chat, step 'maven' (docs/project-files/src/app/maven.py): use a small parser, not a regex
rejected step 'init' (src/app/__init__.py): too big
rejected test 'test_list_tests_sorted'
run tests: exit 0, "2 passed in 0.01s" (last run 14:02)
waiting for your prompt"""


def _sample_review(project: Path) -> Review:
    return Review.model_validate_json((project / REVIEW).read_text())


# A7.1
def test_report_text(project: Path) -> None:
    review = _sample_review(project)
    review.steps[0].status = "accepted"
    review.steps[1].status = "typed"
    review.steps[1].edits = [Edit(by="chat", what="use a small parser, not a regex")]
    review.steps[2].status = "rejected"
    review.steps[2].reason = "too big"
    review.tests[0].status = "accepted"
    review.tests[1].status = "rejected"
    review.tests[2].status = "accepted"
    last_run = RunResult(
        exit_code=0, summary="2 passed in 0.01s", output="..", seconds=0.03, finished_at="2026-12-08T14:02:11"
    )

    report = build_report(review, last_run, AI_DIR)

    assert report == REPORT


# A7.2
def test_report_nothing_changed(project: Path) -> None:
    review = _sample_review(project)
    review.steps[1].edits = []  # the sample's chat edit would be line 3

    report = build_report(review, None, AI_DIR)

    lines = report.splitlines()
    assert lines[0] == "change 004: 0 accepted, 0 typed, 0 rejected, 3 open; tests: 0 accepted, 0 rejected, 3 open"
    assert lines[1] == "changed in the project: none"
    assert lines[2] == "run tests: not run"
    assert lines[3] == "waiting for your prompt"


# A7.3
def test_done_refused_while_open(client: TestClient) -> None:
    login(client)

    response = client.post("/api/done")

    assert response.status_code == 409
    assert "3 steps" in response.json()["detail"]
    assert "3 tests" in response.json()["detail"]


def _decide_all(session: httpx.Client | TestClient) -> None:
    """Reject every step and test, one POST each, through the API like the page does."""
    review = session.get("/api/review").json()
    for item in review["steps"]:
        version = session.get("/api/review").json()["version"]
        session.post(f"/api/steps/{item['id']}/reject", headers={"If-Match": f'"{version}"'}).raise_for_status()
    for item in review["tests"]:
        version = session.get("/api/review").json()["version"]
        session.post(f"/api/tests/{item['name']}/reject", headers={"If-Match": f'"{version}"'}).raise_for_status()


def _start_wait(project: Path) -> tuple[subprocess.Popen[str], str]:
    process = subprocess.Popen(
        [sys.executable, "-m", "change_review", "open", "004", "--wait", "--no-browser", "--port", "0"],
        cwd=project,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    url = first_line(process, timeout=10).removeprefix("Review page: ").strip()
    return process, url


# A7.4
def test_open_wait_exits_on_done(project: Path) -> None:
    process, url = _start_wait(project)
    try:
        base = url.split("/?")[0]
        with httpx.Client(base_url=base, timeout=10) as session:
            session.get(url, follow_redirects=True).raise_for_status()  # the token -> cookie
            _decide_all(session)

            done = session.post("/api/done")

        out, _ = process.communicate(timeout=5)
    finally:
        process.kill()
    expected = build_report(_sample_review(project), None, AI_DIR)
    assert done.status_code == 200
    assert process.returncode == 0
    assert out.strip() == expected
    assert out.strip().splitlines()[-1] == "waiting for your prompt"


# A7.5
def test_open_wait_ctrl_c(project: Path) -> None:
    process, _ = _start_wait(project)
    try:
        process.send_signal(signal.SIGINT)
        _, err = process.communicate(timeout=5)
    finally:
        process.kill()

    assert process.returncode == 130
    assert "stopped before Done" in err


# A7.6
def test_done_without_wait_then_reopen(client: TestClient) -> None:
    login(client)
    _decide_all(client)

    done = client.post("/api/done")

    assert done.status_code == 200
    assert done.json()["report"].endswith("waiting for your prompt")
    assert client.get("/api/review").json()["done"] is True
    assert client.post("/api/reopen").status_code == 204
    assert client.get("/api/review").json()["done"] is False


# A7.7
def test_status_prints_same_report(project: Path) -> None:
    result = run_cli(project, ["status", "004"])

    assert result.returncode == 0
    assert result.stdout.strip() == build_report(_sample_review(project), None, AI_DIR)


# A7.8
def test_check_ok(project: Path) -> None:
    result = run_cli(project, ["check", "004"])

    assert result.returncode == 0
    assert result.stdout.strip().splitlines()[-1] == "OK, 3 steps, 3 tests"


# A7.9
def test_check_missing_in_project_files(project: Path) -> None:
    (project / AI_DIR / "src/app/base.py").unlink()

    result = run_cli(project, ["check", "004"])

    assert result.returncode == 1
    assert "step 'base': no file at docs/project-files/src/app/base.py" in result.stdout.splitlines()


# A7.10
def test_check_missing_test_function(project: Path) -> None:
    test_file = project / AI_DIR / "tests/test_maven.py"
    test_file.write_text(test_file.read_text().replace("def test_no_pom_is_not_maven", "def test_renamed"))

    result = run_cli(project, ["check", "004"])

    assert result.returncode == 1
    expected = "test 'test_no_pom_is_not_maven': not found in docs/project-files/tests/test_maven.py"
    assert expected in result.stdout.splitlines()


# A7.11
def test_check_unlisted_file_warning(project: Path) -> None:
    (project / AI_DIR / "src/app/extra.py").write_text("X = 1\n")

    result = run_cli(project, ["check", "004"])

    assert result.returncode == 0
    assert "warning: not listed in any review: src/app/extra.py" in result.stdout.splitlines()


# A7.12
@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_check_changed_outside_review(project: Path) -> None:
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run([*git, "add", "-A"], cwd=project, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "start"], cwd=project, check=True)
    (project / "tests/test_existing.py").write_text("def test_changed():\n    pass\n")

    result = run_cli(project, ["check", "004"])

    assert result.returncode == 0
    assert "warning: changed outside the review: tests/test_existing.py" in result.stdout.splitlines()


# A7.13
def test_schema_is_fresh(project: Path) -> None:
    result = run_cli(project, ["schema"])

    assert result.returncode == 0
    assert json.loads(result.stdout) == json.loads((REPO / "docs/review.schema.json").read_text())


START = "<!-- change-review:start -->"
END = "<!-- change-review:end -->"


# A7.14
def test_init_fresh_folder(tmp_path: Path) -> None:
    result = run_cli(tmp_path, ["init"])

    assert result.returncode == 0
    assert (tmp_path / "change-review.toml").is_file()
    assert (tmp_path / "docs/project-files").is_dir()
    assert (tmp_path / "docs/project-files/changes").is_dir()
    agents = (tmp_path / "AGENTS.md").read_text()
    assert agents.count(START) == 1
    assert agents.count(END) == 1
    assert "change-review check NNN" in agents
    assert (tmp_path / ".claude/skills/change-review/SKILL.md").is_file()
    assert ".change-review/" in (tmp_path / ".gitignore").read_text().splitlines()


# A7.15
def test_init_twice_updates_block_only(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text(f"top\n{START}\nold rules\n{END}\nbottom\n")
    (tmp_path / "change-review.toml").write_text('ai_dir = "ai"\n')

    result = run_cli(tmp_path, ["init"])

    agents = (tmp_path / "AGENTS.md").read_text()
    assert result.returncode == 0
    assert agents.startswith("top\n")
    assert agents.endswith("bottom\n")
    assert agents.count(START) == 1
    assert "old rules" not in agents
    assert "change-review check NNN" in agents
    assert (tmp_path / "change-review.toml").read_text() == 'ai_dir = "ai"\n'


# A7.16
@pytest.mark.e2e
def test_e2e_done_flow(page: Page, live_server: str) -> None:
    page.goto(live_server)
    done = page.get_by_role("button", name="Done, send to agent")
    expect(done).to_be_disabled()

    for title in ["TestCase and Adapter", "MavenAdapter", "Register the adapter"]:
        page.get_by_role("article", name=title).get_by_role("button", name="Reject this change").click()
        page.get_by_role("textbox", name="Why? (optional)").press("Enter")
    page.get_by_role("tab", name="Tests · 3").click()
    for name in ["test_detect_maven_project", "test_list_tests_sorted", "test_no_pom_is_not_maven"]:
        page.get_by_role("article", name=name).get_by_role("button", name="Reject: don't write this test").click()
        page.get_by_role("textbox", name="Why? (optional)").press("Enter")
    expect(done).to_be_enabled()
    done.click()

    report = page.get_by_role("region", name="Report")
    expect(report).to_contain_text("waiting for your prompt")
    page.get_by_role("button", name="Reopen").click()
    expect(page.get_by_role("article", name="test_detect_maven_project")).to_be_visible()
