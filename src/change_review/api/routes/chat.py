"""POST /api/chat (the answer streams as plain text), GET / DELETE /api/chat/history (PLAN 6.4, M8)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from change_review.actions.chat import ask_chat
from change_review.actions.chat_history_actions import clear_history, read_history
from change_review.api.deps import AppDeps, get_deps
from change_review.core.chat_prompt import ChatTurn

router = APIRouter()


class ChatBody(BaseModel):
    message: str  # "why a parser here?"
    step_id: str | None = None  # "maven", when you clicked "Ask about this step"


# A plain `def`: starting the agent may take a moment; the answer itself streams from a worker thread.
@router.post("/chat", response_class=StreamingResponse)
def post_chat(body: ChatBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> StreamingResponse:
    answer = ask_chat(deps.context, body.message, body.step_id, deps.events.publish)  # refusals raise here: 409
    return StreamingResponse(answer, media_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-cache"})


@router.get("/chat/history", response_model=list[ChatTurn])
def get_history(deps: Annotated[AppDeps, Depends(get_deps)]) -> list[ChatTurn]:
    return read_history(deps.context)


@router.delete("/chat/history", status_code=204)
def delete_history(deps: Annotated[AppDeps, Depends(get_deps)]) -> Response:
    clear_history(deps.context)
    return Response(status_code=204)
