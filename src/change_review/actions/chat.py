"""Ask the chat agent about the change (PLAN M8, M27).

The agent runs in the project folder and reads the files itself; the prompt names them. On your uncommitted work it
may edit files like any agent (the watcher shows the new diff); a commit or a branch is for reading only.
"""

from collections.abc import Callable, Iterator

from change_review.actions.agent_pick import chat_in_use
from change_review.actions.review_context import Change, ReviewContext, load_change
from change_review.actions.templates import read_template
from change_review.adapters.chat_attachments import ChatAttachments
from change_review.adapters.chat_history import ChatHistory
from change_review.core.chat_prompt import EDIT_RULE, READ_ONLY_RULE, ChatTurn, build_chat_prompt
from change_review.core.errors import AttachmentTooLarge, BadAttachment
from change_review.core.ports import AgentOutput
from change_review.settings import Settings, load_settings

MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024  # a big screenshot is a few MB; more is a mistake (M16)


def _quiet(event: str) -> None:
    """The default `publish`: nobody is listening."""


def ask_chat(
    context: ReviewContext,
    message: str,
    publish: Callable[[str], None] = _quiet,
    attachments: list[str] | None = None,
) -> Iterator[str]:
    """Start the chat agent on `message` and return its answer as it comes. Refusals are raised here, before any answer.

    Steps:
    1. Refuse an attachment the page did not upload (M16).
    2. Read the settings again (the gear menu may have changed them).
    3. Build the prompt with the history, and start the agent.
    4. Return the answer; the history is saved when it ends.
    """
    # step 1
    change = load_change(context)
    key = context.state_key(change.number)
    files = attachments or []
    _check_attachments(ChatAttachments(context.project, key), files)
    # step 2
    settings = load_settings(context.project)
    # step 3
    history = ChatHistory(context.project, key)
    prompt = build_chat_prompt(
        prompt_text=prompt_text(settings),
        files_to_read=[*shared_files(context, settings, change), *_changed_files(context, change)],
        edit_rule=_edit_rule(context),
        history=history.read(),
        message=message,
        attachments=files,
    )
    setup = chat_in_use(settings.chat).setup()
    chunks = context.chat_agent.start(setup, context.project, prompt, settings.chat.timeout)
    # step 4
    asked = ChatTurn(role="user", text=message, attachments=files)
    return _answer(chunks, history, asked, publish)


def save_attachment(context: ReviewContext, name: str, data: bytes) -> str:
    """Keep a file pasted in the chat; its path goes with the next question (M16). Over 20 MB -> AttachmentTooLarge."""
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise AttachmentTooLarge(f"{name} is {len(data) // (1024 * 1024)} MB; the chat takes files up to 20 MB.")
    number = load_change(context).number
    return ChatAttachments(context.project, context.state_key(number)).save(name, data)


def prompt_text(settings: Settings) -> str:
    """The prompt from the gear menu, or the default one (templates/chat_prompt.md)."""
    return settings.chat.prompt or read_template("chat_prompt.md")


def shared_files(context: ReviewContext, settings: Settings, change: Change | None = None) -> list[str]:
    """What the chat agent is told to read besides the changed files, for the gear menu too: the goal files that exist,
    and the change's note and review file when it has them."""
    change = change or load_change(context)
    found: list[str] = []
    for goal in settings.goal_files:  # "docs/pieces/README.md"
        if (context.project / goal).is_file():
            found.append(goal)
    if change.notes == "agent" and change.review_file is not None:
        found.append(change.review_file)  # ".change-review/notes/work-all.review.json": in the project folder
    elif change.review_file is not None:
        note = change.review_file.removesuffix(".review.json") + ".md"  # ".../005-parser.md"
        if context.after_path(note).is_file():
            found.append(_shown_path(context, note))
        found.append(_shown_path(context, change.review_file))
    return found


def _changed_files(context: ReviewContext, change: Change) -> list[str]:
    found: list[str] = []
    for file in change.files:
        if file.kind != "deleted":
            found.append(_shown_path(context, file.path))
    return found


def _shown_path(context: ReviewContext, relative_path: str) -> str:
    """The path as the agent in the project folder finds it: "src/app.py", or ".change-review/worktrees/x/app.py"."""
    return context.after_path(relative_path).relative_to(context.project).as_posix()


def _edit_rule(context: ReviewContext) -> str:
    if context.source.kind == "work":
        return EDIT_RULE
    folder = context.after.relative_to(context.project).as_posix()  # ".change-review/worktrees/commit-3f2a9c4"
    return READ_ONLY_RULE.format(folder=folder)


def _check_attachments(attachments: ChatAttachments, files: list[str]) -> None:
    for path in files:
        if not attachments.is_ours(path):
            raise BadAttachment(f"{path} is not a file pasted in this chat.")


def _answer(
    chunks: AgentOutput,
    history: ChatHistory,
    asked: ChatTurn,
    publish: Callable[[str], None],
) -> Iterator[str]:
    """Steps:
    1. Pass each piece of the answer on as it comes. The page went away mid-answer -> stop the agent at once.
    2. Save both turns, and tell the pages to reload.
    """
    # step 1
    text = ""
    ended = False
    try:
        for chunk in chunks:
            text += chunk
            yield chunk
        ended = True
    finally:
        if not ended:
            chunks.stop()
    # step 2
    history.append([asked, ChatTurn(role="agent", text=text)])
    publish("review-changed")
