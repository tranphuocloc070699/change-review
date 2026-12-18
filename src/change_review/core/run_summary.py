"""One test run, boiled down for the page: the exit code, pytest's last line, and the end of the output (piece 4).
Since M37 it also tells a run that tested nothing ("0 passed; 0 failed") from a pass, and holds the lines of a run
that is going on.

Pure: the text comes in from the runner (adapters/test_runner.py); nothing here runs a process.
"""

from dataclasses import dataclass

from pydantic import BaseModel

KEEP_LINES = 300  # the page shows the end of the output; a failing test's trace is at the end
SUMMARY_WORDS = ("passed", "failed", "error")


class TestSetup(BaseModel):
    """One way the project's tests run, found from its files (M33): `cargo test` in `src-tauri`."""

    __test__ = False  # its name starts with "Test": tell pytest it is not a test class

    folder: str  # "src-tauri": from the after side's top; "." = the top
    command: list[str]  # ["cargo", "test"]
    because: str  # "Cargo.toml": the file that decided it


class InstallOffer(BaseModel):
    """A button under the hint that installs what Run tests needs (M36): `Install cargo`, or `Set up pytest`."""

    tool: str  # "cargo"
    label: str  # "Install cargo" | "Set up pytest"
    command: str | None  # typed in the page's terminal; None when `needs` is missing first
    folder: str  # "~/.cargo/bin": where the tool lands
    changes: str | None = None  # "This adds pytest to pyproject.toml and uv.lock, in the review's diff."
    needs: str | None = None  # "Homebrew is needed first: https://brew.sh"; None when nothing is missing


class RunResult(BaseModel):
    exit_code: int  # 0 = all passed; -1 = nothing ran (see `hint`)
    summary: str  # "2 passed in 0.01s": pytest's last line; the hint's first line when nothing ran
    output: str  # the last 300 lines, stdout and stderr together
    seconds: float  # 0.42: how long the run took
    finished_at: str  # "2026-12-08T10:15:02": local time, for "ran at 10:15"
    # M33: what ran, or why nothing did. The page shows `hint` with a Retry button, and one button per setup.
    command: list[str] = []  # ["cargo", "test"]: what ran (or would have); [] when nothing was found
    folder: str = "."  # "src-tauri": where it ran, from the after side's top
    hint: str | None = None  # "Rust tests need cargo. Install it: https://rustup.rs"; None when it ran
    setups: list[TestSetup] = []  # two or more found and none picked yet: the page asks which one
    install: list[InstallOffer] = []  # M36: the tool is missing, or nothing is set up: what the page can install
    no_tests: bool = False  # M37: it ran, but found no test ("0 passed; 0 failed"): the page shows it as a warning


class RunLive(BaseModel):
    """The run going on, as far as it got (M37): GET /api/run/live. After it ends, the last run's lines stay."""

    command: list[str] = []  # ["cargo", "test"]; [] before the command is known (or before the first run)
    folder: str = "."  # "src-tauri"
    started_at: str | None = None  # "2026-12-18T03:15:02.120+00:00": the page draws the timer from it
    lines: list[str] = []  # the last 300 lines so far: ["Compiling tauri v2.1.0", ...]


@dataclass(frozen=True)
class NoTests:
    """How one tool says it found no test (M37), and what a project lacks then."""

    tool: str  # "cargo"
    sign: str  # "0 passed; 0 failed": the words that say nothing was tested
    exits: tuple[int, ...]  # (0,): the exit codes that go with it; pytest says "no tests" with exit 5
    missing: str  # "#[test] functions": for "... but there are no #[test] functions."
    every: tuple[str, ...] = ()  # ("test result:",): each line that starts so must have `sign`; () = anywhere once


# M37: one row per tool. A tool with no row: its summary stays as it is.
NO_TESTS: tuple[NoTests, ...] = (
    NoTests("pytest", "no tests ran", (0, 5), "test_*.py files"),
    # one "test result:" line per crate and per doc-test run; a single "2 passed" means tests ran
    NoTests("cargo", "0 passed; 0 failed", (0,), "#[test] functions", every=("test result:",)),
    # "?   \tapp\t[no test files]" per package; a package with tests says "ok" or "FAIL" instead
    NoTests("go", "[no test files]", (0,), "*_test.go files", every=("?", "ok", "FAIL")),
    NoTests("vitest", "No test files found", (0, 1), "*.test.ts files"),
    NoTests("jest", "No tests found", (0, 1), "*.test.ts files"),
)


def summarize(output: str) -> str:
    """The line that says how it went: from the end, the first line with passed, failed or error in it.

    "..\\n2 passed in 0.01s\\n" -> "2 passed in 0.01s". None of those words -> the last line.
    No output -> "(no output)".
    """
    lines = _non_blank(output)
    for line in reversed(lines):
        lowered = line.lower()
        for word in SUMMARY_WORDS:
            if word in lowered:
                return line.strip("= ")  # pytest frames it: "==== 2 passed in 0.01s ====" -> "2 passed in 0.01s"
    if lines:
        return lines[-1]
    return "(no output)"


def no_tests_found(output: str, exit_code: int) -> NoTests | None:
    """The row of the tool whose output says it found no test (M37), else None.

    "test result: ok. 0 passed; 0 failed; 0 ignored", exit 0 -> the cargo row.
    "test result: ok. 2 passed; 0 failed", exit 0 -> None: tests ran.
    """
    lines = _non_blank(output)
    for row in NO_TESTS:
        if exit_code in row.exits and _says_nothing_ran(row, lines):
            return row
    return None


def no_tests_summary(row: NoTests, command: list[str], folder: str) -> str:
    """ "No tests found in src-tauri: cargo test ran, but there are no #[test] functions." ("." -> "the project")."""
    where = "the project" if folder == "." else folder
    ran = " ".join(command)
    return f"No tests found in {where}: {ran} ran, but there are no {row.missing}."


def last_lines(output: str, keep: int = KEEP_LINES) -> str:
    """The last `keep` lines of `output`: 1000 lines in -> lines 701-1000 out."""
    lines = output.splitlines()
    return "\n".join(lines[-keep:])


def _says_nothing_ran(row: NoTests, lines: list[str]) -> bool:
    """`row.every` empty: `row.sign` is in some line. Else every line that starts with one of `row.every` has the sign,
    and there is at least one such line."""
    if not row.every:
        for line in lines:
            if row.sign in line:
                return True
        return False
    seen = 0
    for line in lines:
        if line.startswith(row.every):
            if row.sign not in line:
                return False
            seen += 1
    return seen > 0


def _non_blank(output: str) -> list[str]:
    found: list[str] = []
    for line in output.splitlines():
        if line.strip():
            found.append(line.strip())
    return found
