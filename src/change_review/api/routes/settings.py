"""GET / PUT /api/settings/chat: the chat's gear menu (PLAN 6.4, M8)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from change_review.actions.chat_settings import ChatSettingsView, get_chat_settings, put_chat_settings
from change_review.api.deps import AppDeps, get_deps
from change_review.core.agents import AgentKind, AgentSetup

router = APIRouter()


class ChatSettingsBody(BaseModel):
    agent: str
    command: list[str]
    prompt: str
    kind: AgentKind = "command"  # M34
    model: str | None = None  # M34, `api`: "anthropic:claude-sonnet-5-5"
    base_url: str | None = None  # M34, `api`


@router.get("/settings/chat", response_model=ChatSettingsView)
def get_settings(deps: Annotated[AppDeps, Depends(get_deps)]) -> ChatSettingsView:
    return get_chat_settings(deps.shown())


@router.put("/settings/chat", response_model=ChatSettingsView)
def put_settings(body: ChatSettingsBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> ChatSettingsView:
    setup = AgentSetup(kind=body.kind, command=body.command, model=body.model, base_url=body.base_url)
    return put_chat_settings(deps.shown(), body.agent, body.command, body.prompt, setup)
