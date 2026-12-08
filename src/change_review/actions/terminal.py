"""`/terminal` in the chat column (M13): which command runs, and starting it in the project folder.

The page talks to it through the WebSocket in `api/routes/terminal.py`; this module knows nothing about sockets.
"""

import os

from change_review.actions.review_context import ReviewContext
from change_review.core.ports import TerminalSession
from change_review.settings import Settings, load_settings


def terminal_command(settings: Settings, shell: str | None) -> list[str]:
    """`[terminal] command` when set; else a new terminal: the user's shell (`$SHELL`, or /bin/sh). Not the chat
    agent: you start whatever you want in it (user, 2026-12-08)."""
    if settings.terminal.command is not None:
        return settings.terminal.command
    return [shell or "/bin/sh"]


def start_terminal(context: ReviewContext, rows: int, cols: int) -> TerminalSession:
    """Read the settings again (the gear menu may have changed the agent), then start the command in the project."""
    settings = load_settings(context.project)
    command = terminal_command(settings, os.environ.get("SHELL"))
    return context.terminal.start(command, context.project, rows, cols)
