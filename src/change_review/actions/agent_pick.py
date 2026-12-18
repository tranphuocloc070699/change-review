"""Which chat agent runs when you chose none: the first of core/agents.py's table that can run here.

Found 2026-12-18: the default was always `agy`, so on a computer without it the first chat failed with "agy not
found". Your own choice in change-review.toml [chat] (agent, kind or command) always wins.
"""

import os
import shutil

from change_review.core.agents import AGENTS, KnownAgent
from change_review.settings import ChatSettings

CHOSEN = {"agent", "kind", "command", "model", "base_url"}  # a [chat] field that picks the agent


def chat_in_use(chat: ChatSettings) -> ChatSettings:
    """Your [chat] when it picks an agent; else the first agent that is ready here; else the default (agy)."""
    if chat.model_fields_set & CHOSEN:
        return chat
    for agent in AGENTS:
        if agent_status(agent) == "ready":
            setup = agent.setup
            return chat.model_copy(
                update={
                    "agent": agent.name,
                    "kind": setup.kind,
                    "command": setup.command,
                    "model": setup.model,
                    "base_url": setup.base_url,
                }
            )
    return chat


def agent_status(agent: KnownAgent) -> str:
    """Steps:
    1. The first program not on PATH: the agent itself -> "not installed"; a helper (npx) -> "needs npx".
    2. An API agent without its key in the environment -> "needs ANTHROPIC_API_KEY".
    """
    # step 1
    for n, program in enumerate(agent.needs):
        if shutil.which(program) is None:
            return "not installed" if n == 0 else f"needs {program}"
    # step 2
    if agent.key is not None and os.environ.get(agent.key, "") == "":
        return f"needs {agent.key}"
    return "ready"
