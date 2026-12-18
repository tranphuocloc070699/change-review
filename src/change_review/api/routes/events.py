"""GET /api/events: the page's live channel (Server-Sent Events, PLAN 2.4).

The page opens it once with `EventSource`; the browser sends the token cookie with it (EventSource can't send headers).
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from change_review.actions.events import event_stream
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


@router.get("/events", response_class=StreamingResponse)
def get_events(deps: Annotated[AppDeps, Depends(get_deps)]) -> StreamingResponse:
    """`event: review-changed` and the others (`run-started`, `run-output`, `run-finished`, `done`) as they happen."""
    # no-cache: a proxy must not hold the stream back. text/event-stream is what EventSource expects.
    headers = {"Cache-Control": "no-cache"}
    return StreamingResponse(event_stream(deps.events), media_type="text/event-stream", headers=headers)
