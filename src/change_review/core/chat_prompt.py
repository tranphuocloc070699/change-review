"""What the chat agent gets with each question: the settings' prompt, the files to read, the edit rule, the recent
history, and your message (PLAN M8, M27).

The chat agent and the terminal agent share files, not a session: the prompt names the files, a CLI agent running in
the project folder reads them itself.
"""

from typing import Literal

from pydantic import BaseModel

HISTORY_TURNS = 10  # how many earlier turns go back to the agent

EDIT_RULE = "If the person asks for a change, edit the project's files directly: the page shows the new diff by itself."
READ_ONLY_RULE = "This change is checked out in {folder} for reading only: answer, but don't change any file."


class ChatTurn(BaseModel):
    role: Literal["user", "agent"]
    text: str  # "why a parser?" / "**Hi** from the agent"
    attachments: list[str] = []  # files the user pasted (M16): [".change-review/chat/attachments/004/1-shot.png"]


def build_chat_prompt(
    prompt_text: str,
    files_to_read: list[str],
    edit_rule: str,
    history: list[ChatTurn],
    message: str,
    attachments: list[str] | None = None,
) -> str:
    """Steps:
    1. The settings' prompt text.
    2. Files to read: the goal files, the change's note and review file, every changed file.
    3. The edit rule.
    4. The last 10 turns.
    5. The files the user pasted (M16), then the message, last, so the agent answers it.
    """
    # step 1
    parts = [prompt_text.strip(), ""]
    # step 2
    parts.append("Files to read:")
    for path in files_to_read:
        parts.append(f"- `{path}`")  # in backticks: a path like __init__.py stays a path in markdown
    # step 3
    parts.extend(["", "Edits:", edit_rule])
    # step 4
    recent = history[-HISTORY_TURNS:]
    if recent:
        parts.extend(["", "The conversation so far:"])
        for turn in recent:
            who = "User" if turn.role == "user" else "You"
            parts.append(f"{who}: {turn.text.strip()}")
    # step 5
    parts.append("")
    if attachments:
        parts.append("Attached files (the user pasted them; read them):")
        for path in attachments:
            parts.append(f"- `{path}`")
    parts.extend(["The user's message:", message.strip()])
    return "\n".join(parts) + "\n"
