"""Done and Reopen: send the report to the terminal agent, or go back to the cards (PLAN M7).

The report is saved in review.json (`done`), so a restart of `change-review open` still shows it (M9).
"""

from collections.abc import Callable
from datetime import datetime

from change_review.actions.review_context import ReviewContext
from change_review.core.errors import ActionRefused
from change_review.core.models import DoneSignal, Review
from change_review.core.report import build_report


def _quiet(event: str) -> None:
    """The default `publish`: nobody is listening."""


def finish_review(context: ReviewContext, publish: Callable[[str], None] = _quiet) -> str:
    """Make the report and mark the review done. Refused while a step or a test is still open.

    Steps:
    1. Load the review; anything still open -> ActionRefused (409) with the counts.
    2. Build the report from the file and its last test run (core/report.py).
    3. Save it as `done` in review.json, tell the pages, and wake the waiting server (wait mode ends the command and
       prints it).
    """
    # step 1
    loaded = context.store.load(context.review_path)
    review = loaded.review
    _check_all_decided(review)
    # step 2
    report = build_report(review, review.last_run, context.settings.ai_dir)
    # step 3
    review.done = DoneSignal(report=report, at=datetime.now().isoformat(timespec="seconds"))
    context.store.save(context.review_path, review, loaded.version)
    publish("review-changed")
    context.done.sent.set()
    return report


def reopen_review(context: ReviewContext, publish: Callable[[str], None] = _quiet) -> None:
    """Leave the Done view. Refused in wait mode: the agent has the report already and the server is stopping."""
    if context.done.wait and context.done.sent.is_set():
        raise ActionRefused(
            "The agent has the report already. Ask it in the terminal to go on, or open the change again."
        )
    _clear_done(context)
    publish("review-changed")


def begin_wait(context: ReviewContext) -> None:
    """`open --wait` starts a new round: forget a Done left in the file by an earlier one.

    Without this, the page would open on the old report, with no Reopen (wait mode), and the agent would wait forever.
    """
    context.done.wait = True
    _clear_done(context)


def sent_report(context: ReviewContext) -> str | None:
    """The report Done saved, or None when the review is not done. `open --wait` prints it when it ends."""
    done = context.store.load(context.review_path).review.done
    if done is None:
        return None
    return done.report


def status_report(context: ReviewContext) -> str:
    """`change-review status 004`: the same report, with the last test run saved in the file."""
    review = context.store.load(context.review_path).review
    return build_report(review, review.last_run, context.settings.ai_dir)


def _clear_done(context: ReviewContext) -> None:
    """Take `done` out of review.json. No write when it is not there, so opening a review changes no file."""
    loaded = context.store.load(context.review_path)
    review = loaded.review
    if review.done is None:
        return
    review.done = None
    context.store.save(context.review_path, review, loaded.version)


def _check_all_decided(review: Review) -> None:
    open_steps = 0
    for step in review.steps:
        if step.status == "open":
            open_steps += 1
    open_tests = 0
    for test in review.tests:
        if test.status == "open":
            open_tests += 1
    if open_steps or open_tests:
        raise ActionRefused(
            f"Can't send yet: {open_steps} steps and {open_tests} tests are still open. Decide each one first."
        )
