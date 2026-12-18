"""POST /api/chat (the answer streams as server-sent events, M34), GET / DELETE /api/chat/history (PLAN 6.4, M8)."""

import asyncio
import json
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from change_review.actions.chat import MAX_ATTACHMENT_BYTES, ask_chat, save_attachment
from change_review.actions.chat_history_actions import clear_history, read_history
from change_review.api.deps import AppDeps, get_deps
from change_review.core.chat_prompt import ChatTurn
from change_review.core.errors import AppError, AttachmentTooLarge

router = APIRouter()


class ChatBody(BaseModel):
    message: str  # "why a parser here?"
    attachments: list[str] = []  # paths POST /api/chat/attachments gave (M16)


class ChatAttachment(BaseModel):
    name: str  # "shot.png", as pasted
    path: str  # ".change-review/chat/attachments/004/1-shot.png", from the project


BINARY_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


# A plain `def`: starting the agent may take a moment; the answer itself streams from a worker thread.
@router.post("/chat", response_class=StreamingResponse)
def post_chat(body: ChatBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> StreamingResponse:
    answer = ask_chat(deps.shown(), body.message, deps.events.publish, body.attachments)  # 409 / 422
    return StreamingResponse(_events(answer), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def _events(answer: Iterator[str]) -> Iterator[str]:
    """The answer as server-sent events (M34): `event: text` per piece, then `event: done`; a failure after the first
    piece is `event: error` (before it, the refusal is a 409)."""
    try:
        for piece in answer:
            yield _event("text", {"text": piece})
    except AppError as error:
        yield _event("error", {"detail": error.detail})
        return
    yield _event("done", {})


def _event(name: str, data: dict[str, str]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"  # "event: text\ndata: {"text": "Hel"}\n\n"


# The raw bytes, not multipart: no extra dependency, and a page on another site can't send this type without a CORS
# preflight, which the server never answers (M16).
@router.post("/chat/attachments", response_model=ChatAttachment, openapi_extra=BINARY_BODY)
async def post_attachment(name: str, request: Request, deps: Annotated[AppDeps, Depends(get_deps)]) -> ChatAttachment:
    """Steps:
    1. Refuse a body over the limit before reading it all, when the browser says its size.
    2. Read it and save it (in a thread: it writes to disk).
    """
    # step 1
    size = request.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_ATTACHMENT_BYTES:
        raise AttachmentTooLarge(f"{name} is too big; the chat takes files up to 20 MB.")
    # step 2
    data = await request.body()
    path = await asyncio.to_thread(save_attachment, deps.shown(), name, data)
    return ChatAttachment(name=name, path=path)


@router.get("/chat/history", response_model=list[ChatTurn])
def get_history(deps: Annotated[AppDeps, Depends(get_deps)]) -> list[ChatTurn]:
    return read_history(deps.shown())


@router.delete("/chat/history", status_code=204)
def delete_history(deps: Annotated[AppDeps, Depends(get_deps)]) -> Response:
    clear_history(deps.shown())
    return Response(status_code=204)
