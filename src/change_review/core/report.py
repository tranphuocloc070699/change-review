"""The plain-text report the terminal agent gets: on Done, and from `change-review status` (PLAN M7, piece 6 step 5).

One function for both, so the agent reads the same lines whichever way it asks. Lines with nothing to say are left out,
except the first (the counts), the second (the changed files), the run line and the last.
"""

from change_review.core.models import Review, Status, Step, TestEntry
from change_review.core.run_summary import RunResult

LAST_LINE = "waiting for your prompt"


def build_report(review: Review, last_run: RunResult | None, ai_dir: str) -> str:
    """Steps:
    1. The counts of steps and tests by status.
    2. The project files Accept or I typed it touched.
    3. Each chat edit (the terminal agent's copy is not the latest any more).
    4. Each rejected step and test, with its reason.
    5. The last test run, then the last line.
    """
    # step 1
    lines = [f"change {review.change}: {_step_counts(review.steps)}; tests: {_test_counts(review.tests)}"]
    # step 2
    changed = _changed_files(review)
    lines.append(f"changed in the project: {', '.join(changed) or 'none'}")
    # step 3
    for step in review.steps:
        for edit in step.edits:
            lines.append(f"edited in chat, step '{step.id}' ({ai_dir}/{step.file}): {edit.what}")
    # step 4
    for step in review.steps:
        if step.status == "rejected":
            lines.append(f"rejected step '{step.id}' ({step.file}){_reason(step.reason)}")
    for test in review.tests:
        if test.status == "rejected":
            lines.append(f"rejected test '{test.name}'{_reason(test.reason)}")
    # step 5
    lines.append(_run_line(last_run))
    lines.append(LAST_LINE)
    return "\n".join(lines)


def _step_counts(steps: list[Step]) -> str:
    """ "1 accepted, 1 typed, 1 rejected, 0 open" """
    counts = _count([step.status for step in steps])
    return (
        f"{counts['accepted']} accepted, {counts['typed']} typed, {counts['rejected']} rejected, {counts['open']} open"
    )


def _test_counts(tests: list[TestEntry]) -> str:
    """ "2 accepted, 1 rejected, 0 open": a test has no "typed" """
    counts = _count([test.status for test in tests])
    return f"{counts['accepted']} accepted, {counts['rejected']} rejected, {counts['open']} open"


def _count(statuses: list[Status]) -> dict[str, int]:
    counts = {"open": 0, "accepted": 0, "typed": 0, "rejected": 0}
    for status in statuses:
        counts[status] += 1
    return counts


def _changed_files(review: Review) -> list[str]:
    """Files of accepted and typed steps, and of accepted tests: sorted, each once."""
    files: set[str] = set()
    for step in review.steps:
        if step.status in ("accepted", "typed"):
            files.add(step.file)
    for test in review.tests:
        if test.status == "accepted":
            files.add(test.file)
    return sorted(files)


def _reason(reason: str | None) -> str:
    """ "too big" -> ": too big"; no reason -> "" """
    if reason is None:
        return ""
    return f": {reason}"


def _run_line(last_run: RunResult | None) -> str:
    if last_run is None:
        return "run tests: not run"
    at = last_run.finished_at[11:16]  # "2026-12-08T14:02:11" -> "14:02"
    return f'run tests: exit {last_run.exit_code}, "{last_run.summary}" (last run {at})'
