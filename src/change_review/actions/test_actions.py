"""What a click on a test card does: Accept (write the test into the project with the mark), Reject, Undo (piece 3).

Same shape as step_actions.py, but Accept merges Python source instead of copying a file, so the two stay separate
(CONVENTIONS, DRY: they change for different reasons). The notes of the merge go back to the page.
"""

from pydantic import Field

from change_review.actions.guards import load_for_write
from change_review.actions.review_context import ReviewContext
from change_review.actions.review_view import ReviewView, build_view
from change_review.core.errors import ActionRefused, TestNotFound
from change_review.core.models import Review, TestEntry
from change_review.core.status import Move, move, reason_after
from change_review.core.test_source import add_test


class MoveTestAnswer(ReviewView):
    notes: list[str] = Field(
        default_factory=list
    )  # ["make_pom is not in tests/test_maven.py: add it by hand (it is in the AI's copy)."]


def move_test(
    context: ReviewContext,
    name: str,
    move_name: Move,
    expected_version: str,
    reason: str | None = None,
) -> MoveTestAnswer:
    """Apply one move to one test and save it. Returns the new view and the notes of the merge.

    Steps:
    1. Load the review; refuse an old change or a stale version (actions/guards.py).
    2. Find the test; none -> TestNotFound (404).
    3. Ask the status table for the new status (a test has no "typed": IllegalMove).
    4. Accept: merge the test into the project's test file (core/test_source.py add_test) and write it.
    5. Set the status and the reason, and save with the version check.
    """
    # step 1
    loaded = load_for_write(context, expected_version)
    review = loaded.review
    # step 2
    test = _find_test(review, name, context.review_path.name)
    # step 3
    new_status = move(test.status, move_name, "test")
    # step 4
    notes: list[str] = []
    if move_name == "accept":
        notes = _accept(context, test)
    # step 5
    test.status = new_status
    test.reason = reason_after(move_name, reason)
    context.store.save(context.review_path, review, loaded.version)
    view = build_view(context)
    return MoveTestAnswer(**view.model_dump(), notes=notes)


def _find_test(review: Review, name: str, file_name: str) -> TestEntry:
    for test in review.tests:
        if test.name == name:
            return test
    raise TestNotFound(f"No test '{name}' in {file_name}")


def _accept(context: ReviewContext, test: TestEntry) -> list[str]:
    workspace = context.workspace
    ai_source = workspace.read_from_project_files(test.file)  # the AI's whole test file
    if ai_source is None:
        raise ActionRefused(f"Can't accept: {workspace.project_files_path(test.file)} is missing.")
    project_source = workspace.read_from_project(test.file)  # None when the project has no such file yet
    try:
        result = add_test(ai_source, project_source, test.name, context.settings.test_mark, test.file)
    except SyntaxError as error:
        raise ActionRefused(f"Can't accept: a copy of {test.file} is not valid Python ({error.msg}).") from error
    workspace.write_to_project(test.file, result.text)
    return result.notes
