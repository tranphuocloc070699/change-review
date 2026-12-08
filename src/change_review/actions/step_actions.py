"""What a click on a step card does: Accept, I typed it, Reject, Undo (piece 2).

One function for the four moves, because they share every step but the middle one: check, find the step, move its
status through the table in core/status.py, do the move's file work, save. A refused click changes nothing.
"""

from change_review.actions.guards import load_for_write
from change_review.actions.review_context import ReviewContext
from change_review.actions.review_view import ReviewView, build_view
from change_review.core.errors import ActionRefused, StepNotFound
from change_review.core.models import Review, Step
from change_review.core.status import Move, move, reason_after


def move_step(
    context: ReviewContext,
    step_id: str,
    move_name: Move,
    expected_version: str,
    reason: str | None = None,
) -> ReviewView:
    """Apply one move to one step and save it. Returns the new view (with the new version).

    Steps:
    1. Load the review; refuse an old change or a stale version (actions/guards.py).
    2. Find the step; none -> StepNotFound (404).
    3. Ask the status table for the new status; a move it doesn't have -> IllegalMove (409).
    4. Do the move's file work: Accept copies the file, I typed it checks the project file. Refused -> ActionRefused.
    5. Set the status and the reason (Reject keeps it, Undo clears it), and save with the version check.
    """
    # step 1
    loaded = load_for_write(context, expected_version)
    review = loaded.review
    # step 2
    step = _find_step(review, step_id, context.review_path.name)
    # step 3
    new_status = move(step.status, move_name, "step")
    # step 4
    if move_name == "accept":
        _accept(context, step)
    if move_name == "typed":
        _check_typed(context, step)
    # step 5
    step.status = new_status
    step.reason = reason_after(move_name, reason)
    context.store.save(context.review_path, review, loaded.version)
    return build_view(context)


def _find_step(review: Review, step_id: str, file_name: str) -> Step:
    for step in review.steps:
        if step.id == step_id:
            return step
    raise StepNotFound(f"No step '{step_id}' in {file_name}")


def _accept(context: ReviewContext, step: Step) -> None:
    workspace = context.workspace
    if workspace.read_from_project_files(step.file) is None:
        raise ActionRefused(f"Can't accept: {workspace.project_files_path(step.file)} is missing.")
    workspace.copy_to_project(step.file)


def _check_typed(context: ReviewContext, step: Step) -> None:
    """I typed it is only true when the project file has the same bytes as the AI's file."""
    state = context.workspace.step_state(step.file)  # "missing" | "same" | "different"
    if state == "missing":
        raise ActionRefused(f"{step.file} is not in the project yet. Type it, save it, then click I typed it.")
    if state == "different":
        raise ActionRefused(f"{step.file} differs from project-files. Make them the same, or Accept to copy it.")
