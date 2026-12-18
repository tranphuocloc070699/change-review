"""The gear menu of the chat: which agent, its command, the prompt, and the files it is told to read (PLAN M8).

M34: the agents of `core/agents.py`, each marked found or not on this computer (its programs on PATH, its key in the
environment), so the menu can offer the ones that will work.
"""

import os
import shutil

from pydantic import BaseModel

from change_review.actions.chat import prompt_text, shared_files
from change_review.actions.review_context import ReviewContext
from change_review.actions.templates import read_template
from change_review.adapters.settings_file import save_chat_settings
from change_review.core.agents import AGENTS, AgentKind, AgentSetup, KnownAgent
from change_review.settings import load_settings


class AgentChoice(BaseModel):
    """One agent of the gear menu's list (M34)."""

    name: str  # "gemini"
    label: str  # "Gemini CLI"
    kind: AgentKind  # "acp"
    command: list[str]  # ["gemini", "--acp"]
    model: str | None  # "anthropic:claude-sonnet-5-5" for an API one
    found: bool  # it can run here now
    status: str  # "ready" | "not installed" | "needs npx" | "needs ANTHROPIC_API_KEY"


class ChatSettingsView(BaseModel):
    agent: str  # a name of the list, or "other"
    kind: AgentKind = "command"  # M34
    command: list[str]  # ["agy", "--mode", "accept-edits", "-p", "{prompt}"]
    model: str | None = None  # M34, `api`
    base_url: str | None = None  # M34, `api`
    prompt: str  # the text in use: yours, or the default
    files: list[str]  # read-only in the menu: ["docs/pieces/README.md", ".../004-maven-tests.md", ...]
    agents: list[AgentChoice] = []  # M34: found ones first, in the table's order


def get_chat_settings(context: ReviewContext) -> ChatSettingsView:
    settings = load_settings(context.project)
    chat = settings.chat
    return ChatSettingsView(
        agent=chat.agent,
        kind=chat.kind,
        command=chat.command,
        model=chat.model,
        base_url=chat.base_url,
        prompt=prompt_text(settings),
        files=shared_files(context, settings),
        agents=agent_choices(),
    )


def put_chat_settings(
    context: ReviewContext,
    agent: str,
    command: list[str],
    prompt: str,
    setup: AgentSetup | None = None,
) -> ChatSettingsView:
    """Save to change-review.toml. The default prompt is saved as no prompt, so a newer default reaches you."""
    custom = None if prompt.strip() == read_template("chat_prompt.md").strip() else prompt
    save_chat_settings(context.project, agent, command, custom, setup)
    return get_chat_settings(context)


def agent_choices() -> list[AgentChoice]:
    """Every agent of the table, marked found or not; the found ones first."""
    found: list[AgentChoice] = []
    missing: list[AgentChoice] = []
    for agent in AGENTS:
        choice = _choice(agent)
        if choice.found:
            found.append(choice)
        else:
            missing.append(choice)
    return found + missing


def _choice(agent: KnownAgent) -> AgentChoice:
    return AgentChoice(
        name=agent.name,
        label=agent.label,
        kind=agent.setup.kind,
        command=agent.setup.command,
        model=agent.setup.model,
        found=_status(agent) == "ready",
        status=_status(agent),
    )


def _status(agent: KnownAgent) -> str:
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
