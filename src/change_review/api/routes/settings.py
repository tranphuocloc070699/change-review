"""GET / PUT /api/settings/chat: the chat's gear menu (PLAN 6.4, M8)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from change_review.actions.chat_settings import ChatSettingsView, get_chat_settings, put_chat_settings
from change_review.api.deps import AppDeps, get_deps

router = APIRouter()


class ChatSettingsBody(BaseModel):
    agent: str
    command: list[str]
    prompt: str


@router.get("/settings/chat", response_model=ChatSettingsView)
def get_settings(deps: Annotated[AppDeps, Depends(get_deps)]) -> ChatSettingsView:
    return get_chat_settings(deps.context)


@router.put("/settings/chat", response_model=ChatSettingsView)
def put_settings(body: ChatSettingsBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> ChatSettingsView:
    return put_chat_settings(deps.context, body.agent, body.command, body.prompt)
