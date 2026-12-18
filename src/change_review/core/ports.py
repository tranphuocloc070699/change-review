"""What actions need from the outside world where a test needs a fake (PLAN 2.1). An adapter does the real work."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from change_review.core.agents import AgentSetup


@dataclass(frozen=True)
class CommandOutput:
    exit_code: int  # 1
    output: str  # stdout and stderr, in the order the command wrote them
    seconds: float  # 0.42


class TestRunner(Protocol):
    __test__ = False  # its name starts with "Test": tell pytest it is not a test class

    def run(
        self, command: list[str], folder: Path, timeout: int, on_line: Callable[[str], None] | None = None
    ) -> CommandOutput:
        """Run `command` in `folder`. Not found -> ActionRefused; longer than `timeout` seconds -> ActionRefused.

        `on_line` gets each line of output as it comes, without its newline (M37): "Compiling tauri v2.1.0".
        """
        ...


class AgentOutput(Protocol):
    """A running agent's output, piece by piece (`for chunk in output`), and a way to end it now (M29)."""

    def __iter__(self) -> Iterator[str]: ...

    def stop(self) -> None:
        """End the agent at once, from any thread: the output ends, even while the agent prints nothing."""
        ...


class ChatAgent(Protocol):
    def start(self, setup: AgentSetup, folder: Path, prompt: str, timeout: int) -> AgentOutput:
        """Start the agent now (not found, or no key -> ActionRefused, raised here) and give its output, piece by
        piece, as soon as each piece comes (M34: not a line at a time).

        A `command` agent: `{prompt}` in `setup.command` is replaced by the prompt; with no `{prompt}`, the prompt goes
        to stdin. Longer than `timeout` seconds -> the agent is stopped and the last piece says so.
        """
        ...


def timeout_note(timeout: int) -> str:
    """The last piece a `ChatAgent` gives when it stopped the agent at `timeout` seconds."""
    return f"\nThe chat agent took longer than {timeout}s and was stopped.\n"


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
