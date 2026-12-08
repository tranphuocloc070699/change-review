"""One test run, boiled down for the page: the exit code, pytest's last line, and the end of the output (piece 4).

Pure: the text comes in from the runner (adapters/test_runner.py); nothing here runs a process.
"""

from pydantic import BaseModel

KEEP_LINES = 300  # the page shows the end of the output; a failing test's trace is at the end
SUMMARY_WORDS = ("passed", "failed", "error")


class RunResult(BaseModel):
    exit_code: int  # 0 = all passed
    summary: str  # "2 passed in 0.01s": pytest's last line
    output: str  # the last 300 lines, stdout and stderr together
    seconds: float  # 0.42: how long the run took
    finished_at: str  # "2026-12-08T10:15:02": local time, for "ran at 10:15"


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


def last_lines(output: str, keep: int = KEEP_LINES) -> str:
    """The last `keep` lines of `output`: 1000 lines in -> lines 701-1000 out."""
    lines = output.splitlines()
    return "\n".join(lines[-keep:])


def _non_blank(output: str) -> list[str]:
    found: list[str] = []
    for line in output.splitlines():
        if line.strip():
            found.append(line.strip())
    return found
