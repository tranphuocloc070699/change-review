"""Read and clear the chat of this change (`/clear` in the chat). The API can't use the adapter itself (PLAN 2.1)."""

from change_review.actions.review_context import ReviewContext, load_change
from change_review.adapters.chat_history import ChatHistory
from change_review.core.chat_prompt import ChatTurn


def _history(context: ReviewContext) -> ChatHistory:
    return ChatHistory(context.project, context.state_key(load_change(context).number))


def read_history(context: ReviewContext) -> list[ChatTurn]:
    return _history(context).read()


def clear_history(context: ReviewContext) -> None:
    _history(context).clear()
