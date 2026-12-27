"""M6 gate: run the project's tests from the page and see pass / fail (PLAN section 7, M6).

A6.1-A6.5 are piece 4's tests through `run_tests`, with `fake_tests.py` or a `python -c` command; A6.6-A6.8 go
through the API; A6.9-A6.10 click in a real browser.
"""

import dataclasses
import itertools
import sys
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.review_context import ReviewContext
from change_review.actions.run_tests import run_tests
from change_review.actions.sources import open_work
from change_review.core.errors import ActionRefused
from helpers import login, watch_frames

pytestmark = pytest.mark.ai_generated

FAKE = str(Path(__file__).parents[1] / "fixtures/fake_tests.py")


def _set_command(project: Path, *args: str) -> None:
    """Point the project's change-review.toml at fake_tests.py with these arguments: ("sleep", "2")."""
    command = ", ".join(f'"{part}"' for part in [sys.executable, FAKE, *args])
    (project / "change-review.toml").write_text(f"test_command = [{command}]\n")


@pytest.fixture
def slow_tests(project: Path) -> None:
    """Listed before `client` / `live_server`, so the server starts with this command."""
    _set_command(project, "sleep", "2")


@pytest.fixture
def failing_tests(project: Path) -> None:
    _set_command(project, "fail")


def _with_command(project: Path, command: list[str], timeout: int = 600) -> ReviewContext:
    context = open_work(project).context
    settings = context.settings.model_copy(update={"test_command": command, "test_timeout": timeout})
    return dataclasses.replace(context, settings=settings)


def _python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


# A6.1
def test_run_passing(project: Path) -> None:
    context = _with_command(project, _python("print('...'); print('3 passed in 0.1s')"))

    result = run_tests(context)

    assert result.exit_code == 0
    assert result.summary == "3 passed in 0.1s"


# A6.2
def test_run_failing(project: Path) -> None:
    code = "import sys; print('.F.'); print('1 failed, 2 passed'); sys.exit(1)"
    context = _with_command(project, _python(code))

    result = run_tests(context)

    assert result.exit_code == 1
    assert result.summary == "1 failed, 2 passed"


# A6.3
def test_run_in_project_folder(project: Path) -> None:
    context = _with_command(project, _python("import os; print(os.getcwd())"))

    result = run_tests(context)

    assert str(project.resolve()) in result.output


# A6.4
def test_run_command_not_found(project: Path) -> None:
    context = _with_command(project, ["no-such-cmd", "test"])

    result = run_tests(context)

    # M33: no refusal any more; the run panel shows the hint with a Retry button
    assert result.hint == "no-such-cmd not found. Install it, or set test_command in change-review.toml."
    assert result.exit_code == -1


# A6.5
def test_run_timeout(project: Path) -> None:
    context = _with_command(project, [sys.executable, FAKE, "sleep", "5"], timeout=1)

    with pytest.raises(ActionRefused, match="took longer than 1s"):
        run_tests(context)


# A6.6
def test_api_run(client: TestClient) -> None:
    login(client)

    response = client.post("/api/run")

    assert response.status_code == 200
    assert response.json()["exit_code"] == 0
    assert response.json()["summary"] == "2 passed in 0.01s"
    last = client.get("/api/run/last")
    assert last.json() == response.json()
    assert client.get("/api/review").json()["last_run"] == response.json()


# A6.7
def test_api_run_twice_is_409(slow_tests: None, client: TestClient) -> None:
    login(client)
    first = threading.Thread(target=client.post, args=["/api/run"])
    first.start()
    threading.Event().wait(0.5)  # let the first run take the lock

    second = client.post("/api/run")

    first.join()
    assert second.status_code == 409
    assert "already running" in second.json()["detail"]


# A6.8
def test_output_keeps_last_300_lines(project: Path) -> None:
    context = _with_command(project, _python("for n in range(1, 1001): print(f'line {n}')"))

    result = run_tests(context)

    lines = result.output.splitlines()
    assert len(lines) == 300
    assert lines[-1] == "line 1000"


# A6.9
@pytest.mark.e2e
def test_e2e_run_tests(page: Page, live_server: str) -> None:
    page.goto(live_server)

    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Run tests").click()

    summary = page.get_by_role("status", name="Test run")
    expect(summary).to_contain_text("2 passed in 0.01s")
    expect(summary.get_by_text("2 passed in 0.01s", exact=True)).to_have_attribute("data-tone", "pass")
    expect(page.get_by_text("2 passed in 0.01s", exact=True).last).to_be_visible()
    page.get_by_role("button", name="Show output").click()
    expect(page.get_by_role("region", name="Test output")).to_contain_text("..")
    # M17: it folds shut with a transition, so it stays in the page, out of reach (inert) and 0 px tall
    page.get_by_role("button", name="Hide output").click()
    output = page.get_by_role("region", name="Test output", include_hidden=True)
    fold = page.locator("[data-open]").filter(has=output).last  # the output's fold, inside the run box's (round 7)
    expect(fold).to_have_attribute("data-open", "false")
    expect(fold).to_have_attribute("inert", "")
    expect(page.get_by_role("region", name="Test output")).to_be_hidden()


# A6.10
@pytest.mark.e2e
def test_e2e_run_tests_fail(page: Page, failing_tests: None, live_server: str) -> None:
    page.goto(live_server)

    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Run tests").click()

    summary = page.get_by_role("status", name="Test run")
    expect(summary.get_by_text("1 failed, 1 passed in 0.02s", exact=True)).to_have_attribute("data-tone", "fail")


# A6.11 (user, 2026-12-09, round 7): the run box grows open, so the tabs under it slide down instead of jumping
@pytest.mark.e2e
def test_e2e_run_box_grows(page: Page, live_server: str) -> None:
    page.goto(live_server)
    expect(page.get_by_role("tablist")).to_be_visible()
    expect(page.get_by_role("status", name="Test run")).to_be_hidden()  # shut, 0 px tall, before the first run
    page.get_by_role("button", name="More actions").click()

    # 5 s: on a busy computer the run takes 2 s to start
    frames = watch_frames(
        page, lambda: page.get_by_role("menuitem", name="Run tests").click(), ['[role="tablist"]'], ms=5000
    )

    tops = [frame["tops"][0] for frame in frames if frame["tops"][0] is not None]
    steps = [abs(after - before) for before, after in itertools.pairwise(tops)]
    assert tops[-1] - tops[0] > 20  # the tabs did move down, by the box's height
    assert max(steps) <= 20, steps  # in small steps, never one jump
    expect(page.get_by_role("status", name="Test run")).to_contain_text("2 passed in 0.01s")
