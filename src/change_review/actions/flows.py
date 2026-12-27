"""GET /api/flows (M38): the flow diagrams the agent drew in the change's review file, one per feature."""

from change_review.actions.review_context import ReviewContext, load_change
from change_review.core.models import Flow


def list_flows(context: ReviewContext) -> list[Flow]:
    """The review file's flows as written; [] when the change has no review file or no flow."""
    change = load_change(context)
    if change.review is None:
        return []
    return change.review.flows
