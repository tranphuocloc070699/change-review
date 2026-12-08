"""What the chat agent gets with each question: the settings' prompt, the files to read, the edit rule, the recent
history, and your message (PLAN M8, piece 6 step 6).

The chat agent and the terminal agent share files, not a session: the prompt names the files, a CLI agent running in
the project folder reads them itself.
"""

from typing import Literal

from pydantic import BaseModel

from change_review.core.models import Review

HISTORY_TURNS = 10  # how many earlier turns go back to the agent
EDIT_RULE = (
    "If you change code, change only the step's file in project-files, never the project's own copy. Then, in the "
    'review.json, set that step\'s "status" to "open" and add {"by": "chat", "what": "<one line: what you changed>"} '
    'to its "edits", so the page shows the step again.'
)


class ChatTurn(BaseModel):
    role: Literal["user", "agent"]
    text: str  # "why a parser?" / "**Hi** from the agent"
    step_id: str | None = None  # the step the user pointed at with "Ask about this step"


def build_chat_prompt(
    prompt_text: str,
    review: Review,
    review_file: str,
    goal_files: list[str],
    ai_dir: str,
    step_id: str | None,
    history: list[ChatTurn],
    message: str,
) -> str:
    """Steps:
    1. The settings' prompt text.
    2. Files to read: the goal files that exist, the change note, the review.json, the step files (only the pointed
       step's, when one is pointed).
    3. The edit rule.
    4. The last 10 turns.
    5. The message, last, so the agent answers it.
    """
    # step 1
    parts = [prompt_text.strip(), ""]
    # step 2
    parts.append("Files to read:")
    note = review_file.removesuffix(".review.json") + ".md"  # ".../004-maven-tests.md"
    for path in [*goal_files, note, review_file]:
        parts.append(f"- `{path}`")  # in backticks: a path like __init__.py stays a path in markdown
    for step in review.steps:
        if step_id is None or step.id == step_id:
            parts.append(f"- `{ai_dir}/{step.file}` (step '{step.id}': {step.title})")
    # step 3
    parts.extend(["", "Edits:", EDIT_RULE])
    # step 4
    recent = history[-HISTORY_TURNS:]
    if recent:
        parts.extend(["", "The conversation so far:"])
        for turn in recent:
            who = "User" if turn.role == "user" else "You"
            parts.append(f"{who}: {turn.text.strip()}")
    # step 5
    parts.append("")
    if step_id is not None:
        parts.append(f"The user asks about step '{step_id}'.")
    parts.extend(["The user's message:", message.strip()])
    return "\n".join(parts) + "\n"
