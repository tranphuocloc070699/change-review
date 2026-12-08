"""Ask the chat agent about the change, and keep the review right when it edits files (PLAN M8, README decision 9).

The safety net runs after every answer: an agent that edits a step's file in project-files but forgets the edit rule
still leaves the step open, with a note, so you review it again.
"""

from collections.abc import Callable, Iterator

from change_review.actions.guards import check_not_old
from change_review.actions.review_context import ReviewContext
from change_review.actions.templates import read_template
from change_review.adapters.chat_history import ChatHistory
from change_review.core.chat_prompt import ChatTurn, build_chat_prompt
from change_review.core.errors import StepNotFound
from change_review.core.models import Edit, Review
from change_review.settings import Settings, load_settings

NO_NOTE = "changed in chat (no note given)"


def _quiet(event: str) -> None:
    """The default `publish`: nobody is listening."""


def ask_chat(
    context: ReviewContext,
    message: str,
    step_id: str | None = None,
    publish: Callable[[str], None] = _quiet,
) -> Iterator[str]:
    """Start the chat agent on `message` and return its answer as it comes. Refusals are raised here, before any answer.

    Steps:
    1. Refuse an old change (the agent would edit files a newer change owns) and an unknown step.
    2. Read the settings again (the gear menu may have changed them) and note every file's hash.
    3. Build the prompt with the history, and start the agent.
    4. Return the answer; the safety net and the history run when it ends.
    """
    # step 1
    review = context.store.load(context.review_path).review
    check_not_old(context, review.change)
    if step_id is not None and _step_index(review, step_id) is None:
        raise StepNotFound(f"No step '{step_id}' in {context.review_path.name}")
    # step 2
    settings = load_settings(context.project)
    before = _Snapshot.take(context, review)
    # step 3
    history = ChatHistory(context.project, review.change)
    prompt = build_chat_prompt(
        prompt_text=prompt_text(settings),
        review=review,
        review_file=context.review_path.relative_to(context.project).as_posix(),
        goal_files=context.workspace.existing(settings.goal_files),
        ai_dir=settings.ai_dir,
        step_id=step_id,
        history=history.read(),
        message=message,
    )
    chunks = context.chat_agent.start(settings.chat.command, context.project, prompt, settings.chat.timeout)
    # step 4
    asked = ChatTurn(role="user", text=message, step_id=step_id)
    return _answer(context, review, before, chunks, history, asked, publish)


def prompt_text(settings: Settings) -> str:
    """The prompt from the gear menu, or the default one (templates/chat_prompt.md)."""
    return settings.chat.prompt or read_template("chat_prompt.md")


def shared_files(context: ReviewContext, settings: Settings) -> list[str]:
    """What the chat agent is told to read, for the gear menu: goal files that exist, the note, the review.json."""
    review_file = context.review_path.relative_to(context.project).as_posix()
    note = review_file.removesuffix(".review.json") + ".md"
    return [*context.workspace.existing(settings.goal_files), note, review_file]


def _answer(
    context: ReviewContext,
    review: Review,
    before: "_Snapshot",
    chunks: Iterator[str],
    history: ChatHistory,
    asked: ChatTurn,
    publish: Callable[[str], None],
) -> Iterator[str]:
    """Steps:
    1. Pass each piece of the answer on as it comes.
    2. Safety net: reopen and note the steps whose file in project-files changed.
    3. Warn about project files the agent changed (they are not undone).
    4. Save both turns, and tell the pages to reload.
    """
    # step 1
    text = ""
    for chunk in chunks:
        text += chunk
        yield chunk
    # step 2
    _reopen_edited_steps(context, review, before)
    # step 3
    after = _Snapshot.take(context, review)
    touched = before.changed_in_project(after)
    if touched:
        warning = f"\nWarning: the chat agent changed project files: {', '.join(touched)}\n"
        text += warning
        yield warning
    # step 4
    history.append([asked, ChatTurn(role="agent", text=text, step_id=asked.step_id)])
    publish("review-changed")


class _Snapshot:
    """The hash of each step's file in project-files, and of each step's and test's file in the project."""

    def __init__(self, ai: dict[str, str | None], project: dict[str, str | None]) -> None:
        self.ai = ai
        self.project = project

    @staticmethod
    def take(context: ReviewContext, review: Review) -> "_Snapshot":
        step_files = [step.file for step in review.steps]
        test_files = [test.file for test in review.tests]
        workspace = context.workspace
        return _Snapshot(
            ai=workspace.fingerprints(step_files, in_project_files=True),
            project=workspace.fingerprints(sorted({*step_files, *test_files}), in_project_files=False),
        )

    def changed_in_project(self, after: "_Snapshot") -> list[str]:
        changed: list[str] = []
        for path, digest in self.project.items():
            if after.project.get(path) != digest:
                changed.append(path)
        return changed


def _reopen_edited_steps(context: ReviewContext, asked_on: Review, before: _Snapshot) -> None:
    """A step whose file in project-files changed must be open, with at least one new `edits` entry."""
    loaded = context.store.load(context.review_path)  # the agent may have written review.json itself
    review = loaded.review
    after = _Snapshot.take(context, review)
    changed = False
    for step in review.steps:
        if before.ai.get(step.file) == after.ai.get(step.file):
            continue
        old_index = _step_index(asked_on, step.id)
        edits_before = len(asked_on.steps[old_index].edits) if old_index is not None else 0
        if len(step.edits) <= edits_before:
            step.edits.append(Edit(by="chat", what=NO_NOTE))
            changed = True
        if step.status != "open":
            step.status = "open"
            step.reason = None
            changed = True
    if changed:
        context.store.save(context.review_path, review, loaded.version)


def _step_index(review: Review, step_id: str) -> int | None:
    for index, step in enumerate(review.steps):
        if step.id == step_id:
            return index
    return None
