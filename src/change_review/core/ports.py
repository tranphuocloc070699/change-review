"""What actions need from the outside world where a test needs a fake (PLAN 2.1). An adapter does the real work."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class CommandOutput:
    exit_code: int  # 1
    output: str  # stdout and stderr, in the order the command wrote them
    seconds: float  # 0.42


class TestRunner(Protocol):
    __test__ = False  # its name starts with "Test": tell pytest it is not a test class

    def run(self, command: list[str], folder: Path, timeout: int) -> CommandOutput:
        """Run `command` in `folder`. Not found -> ActionRefused; longer than `timeout` seconds -> ActionRefused."""
        ...


class GitStatus(Protocol):
    def changed_files(self, folder: Path) -> list[str] | None:
        """Files git sees as changed or new in `folder`: ["tests/test_existing.py"]. None: not a git repo, or no git."""
        ...

    def listed_files(self, folder: Path) -> list[str] | None:
        """Every file git would show in `folder`, tracked or new, without the ignored ones: ["src/app/base.py"].

        None: not a git repo, or no git (the caller walks the folder instead).
        """
        ...

    def committed_text(self, folder: Path, relative_path: str) -> bytes | None:
        """The file as the last commit has it (`git show HEAD:./path`). None: no git, no commit, or not in it."""
        ...


class ChatAgent(Protocol):
    def start(self, command: list[str], folder: Path, prompt: str, timeout: int) -> Iterator[str]:
        """Start the agent now (not found -> ActionRefused, raised here) and give its output, piece by piece.

        `{prompt}` in `command` is replaced by the prompt; with no `{prompt}`, the prompt goes to stdin. Longer than
        `timeout` seconds -> the agent is stopped and the last piece says so.
        """
        ...


class TerminalSession(Protocol):
    """One command running in a pty (M13). Read and wait block, so the server calls them in a thread."""

    def read(self) -> bytes:
        """The next output, as soon as there is some; b"" when the command has ended or the session is closed."""
        ...

    def write(self, data: bytes) -> None:
        """Keys typed in the page: b"hello\r"."""
        ...

    def resize(self, rows: int, cols: int) -> None: ...

    def wait(self) -> int:
        """The command's exit code, once it has ended."""
        ...

    def close(self) -> None:
        """Stop the command (and what it started) and free the pty. Safe to call twice."""
        ...


class Terminal(Protocol):
    def start(self, command: list[str], folder: Path, rows: int, cols: int) -> TerminalSession:
        """Start `command` in `folder` with a pty of this size. Not found -> ActionRefused."""
        ...
