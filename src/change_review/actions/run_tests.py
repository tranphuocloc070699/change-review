"""Run the project's tests from the page: one run at a time, the last result kept in review.json (piece 4, M9)."""

from collections.abc import Callable
from datetime import datetime

from change_review.actions.review_context import ReviewContext
from change_review.core.errors import RunBusy
from change_review.core.run_summary import RunResult, last_lines, summarize


def _quiet(event: str) -> None:
    """The default `publish`: nobody is listening (a test, or the CLI)."""


def run_tests(context: ReviewContext, publish: Callable[[str], None] = _quiet) -> RunResult:
    """Run `settings.test_command` in the project and keep the result.

    Steps:
    1. Take the lock without waiting; a run is going on -> RunBusy (409).
    2. Tell the pages a run started (they show "Running…").
    3. Run it (adapters/test_runner.py), then boil the output down to one line and the last 300 lines.
    4. Save it as `last_run` in review.json, so every page and a restart see it; tell the pages it finished, even
       when the run was refused.
    """
    runs = context.runs
    # step 1
    if not runs.start():
        raise RunBusy("Tests are already running. Wait for that run to finish.")
    try:
        # step 2
        publish("run-started")
        # step 3
        settings = context.settings
        done = context.runner.run(settings.test_command, context.project, settings.test_timeout)
        result = RunResult(
            exit_code=done.exit_code,
            summary=summarize(done.output),
            output=last_lines(done.output),
            seconds=round(done.seconds, 2),
            finished_at=datetime.now().isoformat(timespec="seconds"),
        )
        # step 4
        loaded = context.store.load(context.review_path)  # loaded again now: a page may have saved during the run
        review = loaded.review
        review.last_run = result
        context.store.save(context.review_path, review, loaded.version)
        return result
    finally:
        runs.finish()
        publish("run-finished")


def last_run(context: ReviewContext) -> RunResult | None:
    """The last run saved in review.json, None before the first."""
    return context.store.load(context.review_path).review.last_run
