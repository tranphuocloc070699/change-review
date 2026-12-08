"""The gear menu of the chat: which agent, its command, the prompt, and the files it is told to read (PLAN M8)."""

from pydantic import BaseModel

from change_review.actions.chat import prompt_text, shared_files
from change_review.actions.review_context import ReviewContext
from change_review.actions.templates import read_template
from change_review.adapters.settings_file import save_chat_settings
from change_review.settings import load_settings


class ChatSettingsView(BaseModel):
    agent: str  # "agy" | "claude" | "gemini" | "codex" | "other"
    command: list[str]  # ["agy", "--mode", "accept-edits", "-p", "{prompt}"]
    prompt: str  # the text in use: yours, or the default
    files: list[str]  # read-only in the menu: ["docs/pieces/README.md", ".../004-maven-tests.md", ...]


def get_chat_settings(context: ReviewContext) -> ChatSettingsView:
    settings = load_settings(context.project)
    return ChatSettingsView(
        agent=settings.chat.agent,
        command=settings.chat.command,
        prompt=prompt_text(settings),
        files=shared_files(context, settings),
    )


def put_chat_settings(context: ReviewContext, agent: str, command: list[str], prompt: str) -> ChatSettingsView:
    """Save to change-review.toml. The default prompt is saved as no prompt, so a newer default reaches you."""
    custom = None if prompt.strip() == read_template("chat_prompt.md").strip() else prompt
    save_chat_settings(context.project, agent, command, custom)
    return get_chat_settings(context)
