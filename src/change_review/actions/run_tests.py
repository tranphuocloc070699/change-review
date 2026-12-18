"""Run the project's tests from the page: one run at a time, the last result kept for the session (piece 4, M27).

The command is `test_command` from change-review.toml, or (M33) the one the project's files show. When it can't run,
the result says why instead (`hint`): the tool to install, how to set up tests, or "pick one of these setups".
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from change_review.actions.review_context import ReviewContext
from change_review.actions.test_runs import Throttle
from change_review.actions.test_setups import (
    find_setups,
    find_tool,
    keep_pick,
    picked_folder,
    present_tools,
    suffixes_seen,
)
from change_review.core.errors import ActionRefused, RunBusy
from change_review.core.run_summary import (
    InstallOffer,
    RunLive,
    RunResult,
    TestSetup,
    last_lines,
    no_tests_found,
    no_tests_summary,
    summarize,
)
from change_review.core.test_command import JUSTFILE_NAMES, TWO_FOUND, install_hint, is_just, pin_just, setup_hint
from change_review.core.tool_install import install_offer, setup_offers


def _quiet(event: str) -> None:
    """The default `publish`: nobody is listening (a test, or the CLI)."""


def run_tests(context: ReviewContext, publish: Callable[[str], None] = _quiet, folder: str | None = None) -> RunResult:
    """Run the test command in `test_folder` of the after side (the project, or the commit's worktree), and keep the
    result. `folder`: the setup you picked on the page ("src-tauri", M33); it is kept for the next runs.

    Steps:
    1. Take the lock without waiting; a run is going on -> RunBusy (409).
    2. Tell the pages a run started (they show "Running…").
    3. Pick the command: from the settings, or found (M33). Can't run (nothing found, two found, the tool missing)
       -> a result with `hint` and no run.
    4. Run it in the folder (adapters/test_runner.py). A `just` command gets the nearest justfile and this folder
       pinned, so `just` can't run it in the project root (M17). Each line is kept as it comes, and the pages hear
       "run-output" at most 4 times a second (M37). Then boil the output down to one line and the last 300 lines;
       a run that tested nothing says so (M37: "No tests found in src-tauri: ...").
    5. Keep it as the session's last run, so every page sees it; tell the pages it finished, even when the run was
       refused.
    """
    runs = context.runs
    # step 1
    if not runs.start():
        raise RunBusy("Tests are already running. Wait for that run to finish.")
    try:
        # step 2
        publish("run-started")
        # step 3
        settings = context.settings
        top = (context.after / settings.test_folder).resolve()  # ".../test-manager", or ".../worktrees/x/backend"
        if not top.is_dir():
            raise ActionRefused(f"Can't run the tests: there is no folder {settings.test_folder} in the project.")
        plan = _plan(context, top, folder)
        if isinstance(plan, RunResult):
            runs.last = plan
            return plan
        # step 4
        where = (top / plan.folder).resolve()  # ".../src-tauri"
        command, note = _pinned_command(plan.runs, where, context.after.resolve())
        runs.runs_now(plan.command, plan.folder)
        if note:
            runs.add_line(note.rstrip("\n"))
        publish("run-output")  # the page names the command now, before the first line comes
        tell = Throttle(_publish_output(publish))
        try:
            done = context.runner.run(command, where, settings.test_timeout, _keep_line(runs.add_line, tell))
        finally:
            tell.cancel()
        output = note + done.output
        empty = no_tests_found(output, done.exit_code)
        summary = summarize(output) if empty is None else no_tests_summary(empty, plan.command, plan.folder)
        result = RunResult(
            exit_code=done.exit_code,
            summary=summary,
            output=last_lines(output),
            seconds=round(done.seconds, 2),
            finished_at=_now(),
            command=plan.command,
            folder=plan.folder,
            no_tests=empty is not None,
        )
        # step 5
        runs.last = result
        return result
    finally:
        runs.finish()
        publish("run-finished")


def last_run(context: ReviewContext) -> RunResult | None:
    """The last run of this session, None before the first."""
    return context.runs.last


def live_run(context: ReviewContext) -> RunLive:
    """The run going on, as far as it got (M37); after it ends, the last run's lines."""
    return context.runs.live()


def _publish_output(publish: Callable[[str], None]) -> Callable[[], None]:
    """`publish("run-output")`, as a function of nothing, for the throttle."""

    def send() -> None:
        publish("run-output")

    return send


def _keep_line(add_line: Callable[[str], None], tell: Throttle) -> Callable[[str], None]:
    """The runner's `on_line`: keep the line for GET /api/run/live, then tell the pages (throttled)."""

    def on_line(line: str) -> None:
        add_line(line)
        tell()

    return on_line


@dataclass(frozen=True)
class _Plan:
    command: list[str]  # ["cargo", "test"]
    folder: str  # "src-tauri", from the test folder; "." = itself
    runs: list[str]  # what runs: the command, with the tool's full path when it is not on PATH (M36)


def _plan(context: ReviewContext, top: Path, picked: str | None) -> _Plan | RunResult:
    """What to run, or the result that says why nothing runs (M33).

    Steps:
    1. `test_command` in change-review.toml wins, in the test folder itself.
    2. Else find the setups under the test folder. None -> how to set up tests, with a `Set up` button per language
       (M36).
    3. One -> it. Two or more -> the one picked now (kept for next time), or the one picked before; else ask.
    4. Its tool is not installed -> where to get it, and the `Install <tool>` button (M36). Found outside PATH
       (`~/.cargo/bin/cargo`) -> run that one.
    """
    # step 1
    if context.settings.test_command is not None:
        command, folder = context.settings.test_command, "."
    else:
        # step 2
        setups = find_setups(top)
        if not setups:
            offers = setup_offers(suffixes_seen(top), present_tools(top), str(top))
            return _hint(setup_hint(suffixes_seen(top)), [], ".", install=offers)
        # step 3
        chosen = _chosen(context.project, setups, picked)
        if chosen is None:
            return _hint(TWO_FOUND, [], ".", setups)
        command, folder = chosen.command, chosen.folder
    # step 4
    where = (top / folder).resolve()  # ".../src-tauri"
    found = find_tool(command[0], where)
    if found is None:
        return _missing(command, folder, where)
    return _Plan(command=command, folder=folder, runs=[found, *command[1:]])


def _missing(command: list[str], folder: str, where: Path) -> RunResult:
    """The hint for a missing tool: M33's line, the `Install` button, and what it needs first when that is missing:
    "Go tests need go. Install it: https://go.dev/dl/" + "Homebrew is needed first: https://brew.sh"."""
    tool = command[0]
    offer = install_offer(tool, present_tools(where), str(where))
    lines = [install_hint(tool)]
    if offer is not None and offer.needs is not None:
        lines.append(offer.needs)
    offers = [offer] if offer is not None else []
    return _hint("\n".join(lines), command, folder, install=offers)


def _chosen(project: Path, setups: list[TestSetup], picked: str | None) -> TestSetup | None:
    """The setup to run: the only one; else the one picked now (and keep it), else the one kept before; else None."""
    if len(setups) == 1:
        return setups[0]
    for setup in setups:
        if setup.folder == picked:
            keep_pick(project, setup.folder)
            return setup
    kept = picked_folder(project)
    for setup in setups:
        if setup.folder == kept:
            return setup
    return None


def _hint(
    text: str,
    command: list[str],
    folder: str,
    setups: list[TestSetup] | None = None,
    install: list[InstallOffer] | None = None,
) -> RunResult:
    """A result with no run: exit -1, the hint's first line as the summary."""
    return RunResult(
        exit_code=-1,
        summary=text.splitlines()[0],
        output="",
        seconds=0,
        finished_at=_now(),
        command=command,
        folder=folder,
        hint=text,
        setups=setups or [],
        install=install or [],
    )


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _pinned_command(command: list[str], folder: Path, project: Path) -> tuple[list[str], str]:
    """The command to run, and a line for the output when the justfile came from a parent folder ("" when not).

    It looks where `just` would, but stops at the project root. None found -> the command as it is: `just` says so.
    """
    if not is_just(command):
        return command, ""
    for here in _up_to(folder, project):
        for name in JUSTFILE_NAMES:
            justfile = here / name
            if justfile.is_file():
                note = "" if here == folder else _note(here, folder, project)
                return pin_just(command, justfile, folder), note
    return command, ""


def _up_to(folder: Path, project: Path) -> list[Path]:
    """.../backend -> [.../backend, ...]: the folder and its parents, up to the project."""
    parents = [parent for parent in folder.parents if parent.is_relative_to(project)]
    return [folder, *parents]


def _note(here: Path, folder: Path, project: Path) -> str:
    """The line for the output: "(no justfile in backend: used the one in ., and ran in …)"."""
    inside = folder.relative_to(project).as_posix()
    return f"(no justfile in {inside}: used the one in {here.relative_to(project).as_posix()}, and ran in {inside})\n"
