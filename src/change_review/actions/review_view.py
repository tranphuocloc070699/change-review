"""What the page shows: the review joined with the files on disk (piece 1 step 2).

`build_view` reads the review file again on every call, so a change an agent made shows on the next request. The models
here are the API's answer: FastAPI turns them into the OpenAPI schema, and M3 makes the page's types from it (PLAN 2.6).
"""

from pydantic import BaseModel

from change_review.actions.review_context import ReviewContext
from change_review.adapters.workspace import State
from change_review.core.models import Review, Step, TestEntry
from change_review.core.run_summary import RunResult
from change_review.core.status import Move, allowed_moves
from change_review.core.test_source import find_test_function


class StepView(Step):
    code: str | None  # the file in project-files; None when it is missing
    ai_file: str  # where the AI's copy is: "docs/project-files/src/app/base.py" (M15: the badges name it)
    state: State  # "missing" | "same" | "different"
    warning: str | None  # "docs/project-files/src/app/base.py is missing"
    actions: list[Move]  # the buttons the page may show: ["accept", "typed", "reject"]


class TestView(TestEntry):
    code: str | None  # the test function with its decorators; None when not found
    ai_file: str  # "docs/project-files/tests/test_maven.py"
    actions: list[Move]


class ReviewView(BaseModel):
    change: str  # "004"
    title: str
    version: str  # "3f2a9c41d07be815": every write sends it back (M4)
    open_count: int  # steps + tests still open; Done waits for 0 (M7)
    steps: list[StepView]
    tests: list[TestView]
    last_run: RunResult | None  # the last test run saved in review.json, None before the first
    running: bool  # a test run is going on: the page shows "Running…" (M6)
    done: bool  # you clicked Done (saved in review.json): the page shows the report instead of the cards
    report: str | None  # the report Done sent, None before Done and after Reopen
    wait: bool  # `open --wait`: after Done the agent has it and Reopen is gone
    read_only: bool  # True when a newer change exists (PLAN 2.3)
    newer_change: str | None  # "010", or None


def build_view(context: ReviewContext) -> ReviewView:
    """Load the review and add, for each step and test, its code, its state and its buttons.

    Steps:
    1. Load the review file (the version comes with it).
    2. Is there a newer change? Then nothing can be decided here.
    3. Build each step's view and each test's view.
    4. Count what is still open.
    """
    # step 1
    loaded = context.store.load(context.review_path)
    review = loaded.review
    # step 2
    newer = context.store.newer_change(review.change)  # "010" or None
    read_only = newer is not None
    # step 3
    steps = [_step_view(context, step, read_only) for step in review.steps]
    tests = [_test_view(context, test, read_only) for test in review.tests]
    # step 4
    open_count = 0
    for item in [*review.steps, *review.tests]:
        if item.status == "open":
            open_count += 1
    return ReviewView(
        change=review.change,
        title=review.title,
        version=loaded.version,
        open_count=open_count,
        steps=steps,
        tests=tests,
        read_only=read_only,
        newer_change=newer,
        last_run=review.last_run,
        running=context.runs.running,
        done=review.done is not None,
        report=_report_or_none(review),
        wait=context.done.wait,
    )


def _report_or_none(review: Review) -> str | None:
    if review.done is None:
        return None
    return review.done.report


def _step_view(context: ReviewContext, step: Step, read_only: bool) -> StepView:
    workspace = context.workspace
    code = workspace.read_from_project_files(step.file)
    ai_file = workspace.project_files_path(step.file)  # "docs/project-files/src/app/base.py"
    warning = None
    if code is None:
        warning = f"{ai_file} is missing"
    return StepView(
        **step.model_dump(),
        code=code,
        ai_file=ai_file,
        state=workspace.step_state(step.file),
        warning=warning,
        actions=allowed_moves(step.status, "step", read_only),
    )


def _test_view(context: ReviewContext, test: TestEntry, read_only: bool) -> TestView:
    source = context.workspace.read_from_project_files(test.file)  # the whole test file in project-files
    code = None
    if source is not None:
        code = _find_or_none(source, test.name)
    return TestView(
        **test.model_dump(),
        code=code,
        ai_file=context.workspace.project_files_path(test.file),
        actions=allowed_moves(test.status, "test", read_only),
    )


def _find_or_none(source: str, name: str) -> str | None:
    try:
        return find_test_function(source, name)
    except SyntaxError:
        return None  # the AI's test file doesn't parse; the card shows no code (`check` names the problem in M7)
