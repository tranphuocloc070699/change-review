"""The agent writes the notes on demand (M29): for a change with no review file, a button (or `change-review notes`)
asks the chat agent.

The agent prints the review as JSON; change-review checks it with `check`'s rules and writes the file itself, into
`.change-review/notes/` (never the project's files), so it works on a commit or a branch too and a broken answer
never lands on disk. One job at a time; it runs in a thread, so leaving the page doesn't stop it.
"""

import json
import threading
from collections import deque
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from change_review.actions.agent_pick import chat_in_use
from change_review.actions.check import review_errors
from change_review.actions.picks import Picks
from change_review.actions.review_context import ReviewContext, agent_notes_path, explained, load_change
from change_review.actions.sources import open_work
from change_review.actions.templates import read_template
from change_review.adapters.review_store import load_review_text
from change_review.core.errors import AppError, BadReview, HasNotes, NotesBusy, NotesStopped
from change_review.core.models import Review, review_schema
from change_review.core.ports import AgentOutput
from change_review.settings import load_settings

KEPT_LINES = 200  # the agent's last output lines the page shows
MAX_DIFF = 200_000  # characters of diff in the prompt; more is cut, with a note
LAST_LINE = "Print only the JSON."  # the prompt's last line
RULES_FILE = "CHANGE_REVIEW.md"  # the project's rules, written by `init`; else the built-in ones
ASKING_AGAIN = "-- the answer had problems; asking once more --"


class NotesJob(BaseModel):
    running: bool
    lines: list[str]  # the agent's last 200 output lines: ["Reading the diff…", "{", ...]
    error: str | None  # "question 1: lines 40-44 are past the end of src/app.py (14 lines)"; "Stopped."


class NotesJobs:
    """The one notes job of this server. `start` takes it without waiting; a second start -> NotesBusy (409)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()  # guards the fields below; the job's thread writes them
        self._running = False
        self._lines: deque[str] = deque(maxlen=KEPT_LINES)
        self._error: str | None = None
        self._stop = threading.Event()
        self._agent: AgentOutput | None = None  # the agent running right now, so Stop can end it

    def view(self) -> NotesJob:
        with self._lock:
            return NotesJob(running=self._running, lines=list(self._lines), error=self._error)

    def start(self, context: ReviewContext, publish: Callable[[str], None]) -> NotesJob:
        """Steps:
        1. Refuse when a job runs; else take it and forget the last one's output.
        2. Run the job in its own thread; answer at once.
        """
        # step 1
        with self._lock:
            if self._running:
                raise NotesBusy("Notes are being written.")
            self._running = True
            self._lines.clear()
            self._error = None
            self._stop.clear()
        # step 2
        threading.Thread(target=self._run, args=[context, publish], daemon=True).start()
        return self.view()

    def stop(self) -> NotesJob:
        """Stop the job now.

        Steps:
        1. Raise the flag: the job sees it and ends with "Stopped.", and won't start the agent again.
        2. Kill the agent that runs right now: its output ends at once, even when it prints nothing for a minute.
        """
        # step 1
        self._stop.set()
        # step 2
        with self._lock:
            agent = self._agent
        if agent is not None:
            agent.stop()
        return self.view()

    def _started(self, agent: AgentOutput | None) -> None:
        """The job tells which agent runs now (None: none); a Stop that came just before ends it at once."""
        with self._lock:
            self._agent = agent
        if agent is not None and self._stop.is_set():
            agent.stop()

    def _run(self, context: ReviewContext, publish: Callable[[str], None]) -> None:
        def on_line(line: str) -> None:
            with self._lock:
                self._lines.append(line)
            publish("notes-changed")

        try:
            write_notes(context, on_line, self._stop, self._started)
            publish("review-changed")
        except AppError as error:
            with self._lock:
                self._error = error.detail
        finally:
            with self._lock:
                self._running = False
            publish("notes-changed")


def notes_command(project: Path, photo: str | None, on_line: Callable[[str], None]) -> str:
    """`change-review notes [004]`: the same job as the page's button, in the terminal; the agent's output is printed
    as it comes. Returns where the notes went: ".change-review/notes/work-all.review.json".

    Steps:
    1. Your uncommitted work, as `open` sees it; with a photo's name, that photo's choice (PickNotFound if none).
    2. A change whose diff has a review file needs none: HasNotes.
    3. Write the notes, and say where.
    """
    # step 1
    picks = Picks(open_work(project).context)
    if photo is not None:
        picks.pick(photo)
    context = picks.current()
    # step 2
    change = load_change(context)
    if change.notes == "file":
        raise HasNotes(f"This change has a review file ({change.review_file}): its notes are the ones the page uses.")
    # step 3
    write_notes(context, on_line, threading.Event())
    return agent_notes_path(context).relative_to(project).as_posix()


def _nobody(agent: AgentOutput | None) -> None:
    """The default `started`: nobody can press Stop (`change-review notes`: Ctrl+C ends the whole command)."""


def write_notes(
    context: ReviewContext,
    on_line: Callable[[str], None],
    stop: threading.Event,
    started: Callable[[AgentOutput | None], None] = _nobody,
) -> None:
    """Ask the agent for the notes of the choice `context` shows, check them, and save them.

    Steps:
    1. What is explained: the base commit and the after side's tree (kept in the file as `for`), and the diff.
    2. The prompt: the rules, the schema, where the files are, the diff, then "Print only the JSON."
    3. Ask the agent; check its answer. Problems -> ask once more, with them; still problems -> BadReview.
    4. Write `.change-review/notes/<key>.review.json`, with `for`.
    """
    # step 1
    git = context.git
    explains = explained(context)  # "a1b2c3d...e78d10b..."
    change = load_change(context)
    diff = git.patch(context.source.base, context.source.head)
    if len(diff) > MAX_DIFF:
        diff = diff[:MAX_DIFF] + "\n[the diff is cut here: it is longer than the agent is given]\n"
    # step 2
    prompt = _prompt(context, [file.path for file in change.files if file.kind != "deleted"], diff)
    # step 3
    review, problems = _ask(context, prompt, on_line, stop, started)
    if problems:
        on_line(ASKING_AGAIN)
        listed = "\n- ".join(problems)
        # The problems go before the last line: the prompt still ends with "Print only the JSON."
        start = prompt.removesuffix(f"{LAST_LINE}\n")
        again = f"{start}Your last answer had these problems; fix them all:\n- {listed}\n\n{LAST_LINE}\n"
        review, problems = _ask(context, again, on_line, stop, started)
    if review is None or problems:
        raise BadReview("The agent's notes still had problems: " + "; ".join(problems))
    # step 4
    data = review.model_dump(mode="json", exclude_none=True)
    data["change"] = "000"
    data["for"] = explains
    path = agent_notes_path(context)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)  # all at once: the page never reads half a file


def _prompt(context: ReviewContext, files: list[str], diff: str) -> str:
    rules_file = context.project / RULES_FILE
    rules = rules_file.read_text(encoding="utf-8") if rules_file.is_file() else read_template("change_review_rules.md")
    folder = context.after.relative_to(context.project).as_posix()  # "." or ".change-review/worktrees/commit-3f2a9c4"
    text = read_template("notes_prompt.md").format(
        rules=rules.strip(),
        schema=json.dumps(review_schema(), indent=2),
        folder="the project folder" if folder == "." else folder,
        files=", ".join(f"`{path}`" for path in files),
        diff=diff.rstrip(),
    )
    return f"{text.rstrip()}\n\n{LAST_LINE}\n"


def _ask(
    context: ReviewContext,
    prompt: str,
    on_line: Callable[[str], None],
    stop: threading.Event,
    started: Callable[[AgentOutput | None], None],
) -> tuple[Review | None, list[str]]:
    """Run the agent once; its review and what is wrong with it ([] = fine).

    Steps:
    1. Start the chat's agent command in the project folder, tell the job it runs (Stop kills it), and pass each
       output line on until the output ends: the agent finished, or Stop killed it.
    2. Stopped -> NotesStopped "Stopped."
    3. The JSON: from the first "{" to the last "}" (an agent may wrap it in ```json).
    4. Check it as `check` does, with the after side's files.
    """
    # step 1
    settings = load_settings(context.project)
    agent = context.chat_agent.start(chat_in_use(settings.chat).setup(), context.project, prompt, settings.chat.timeout)
    started(agent)  # from now on, Stop kills it
    try:
        output = _collect(agent, on_line)
    finally:
        started(None)
    # step 2
    if stop.is_set():
        raise NotesStopped("Stopped.")
    # step 3
    first = output.find("{")
    last = output.rfind("}")
    if first < 0 or last < first:
        return None, ["no JSON object in the answer"]
    try:
        review = load_review_text(output[first : last + 1], "the answer")
    except AppError as error:
        return None, [error.detail]
    # step 4
    return review, review_errors(review, context.after)


def _collect(agent: AgentOutput, on_line: Callable[[str], None]) -> str:
    """The agent's whole output, each line passed on once it is whole. The pieces come as the agent prints them
    (M34), so a line may come in two pieces, or two lines in one."""
    text = ""
    line = ""  # the line being printed: "Reading the di"
    for chunk in agent:
        text += chunk
        line += chunk
        while "\n" in line:
            whole, line = line.split("\n", 1)
            on_line(whole)
    if line != "":
        on_line(line)
    return text
