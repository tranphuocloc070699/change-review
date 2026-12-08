"""Runs the chat agent's command (`agy -p "<prompt>"` by default) and gives its output as it comes (PLAN M8)."""

import queue
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from change_review.core.errors import ActionRefused

PLACEHOLDER = "{prompt}"
END = None  # what the reader thread puts in the queue when the agent's output ends


class SubprocessChatAgent:
    """The real `ChatAgent`: a child process in the project folder, so a CLI agent reads the files itself."""

    def start(self, command: list[str], folder: Path, prompt: str, timeout: int) -> Iterator[str]:
        """Steps:
        1. Put the prompt in place of `{prompt}`; no placeholder -> it goes to stdin.
        2. Start the process now, so "not found" is a refusal before any answer streams.
        3. Return the reader: lines as they come, until the end or the timeout.
        """
        # step 1
        argv: list[str] = []
        for part in command:
            argv.append(part.replace(PLACEHOLDER, prompt))
        to_stdin = argv == command  # nothing was replaced
        # step 2
        try:
            process = subprocess.Popen(
                argv,
                cwd=folder,
                stdin=subprocess.PIPE if to_stdin else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,  # line-buffered on our side
            )
        except FileNotFoundError as error:
            raise ActionRefused(
                f"{command[0]} not found. Install it, or pick another agent in Chat settings (the gear in the chat)."
            ) from error
        if to_stdin:
            threading.Thread(target=_write_prompt, args=[process, prompt], daemon=True).start()
        # step 3
        return _read(process, timeout)


def _write_prompt(process: subprocess.Popen[str], prompt: str) -> None:
    """In its own thread: a long prompt could fill the pipe while the agent is still writing its own output."""
    assert process.stdin is not None
    try:
        process.stdin.write(prompt)
        process.stdin.close()
    except BrokenPipeError:
        pass  # the agent ended without reading it


def _read(process: subprocess.Popen[str], timeout: int) -> Iterator[str]:
    """Each output line as soon as the agent prints it; past the deadline, stop the agent and say so."""
    lines: queue.Queue[str | None] = queue.Queue()
    threading.Thread(target=_pump, args=[process, lines], daemon=True).start()
    deadline = time.monotonic() + timeout
    try:
        while True:
            left = deadline - time.monotonic()
            try:
                line = lines.get(timeout=max(left, 0))
            except queue.Empty:
                process.kill()
                yield f"\nThe chat agent took longer than {timeout}s and was stopped.\n"
                return
            if line is None:  # END: the agent closed its output
                return
            yield line
    finally:
        if process.poll() is None:
            process.kill()  # the page went away mid-answer
        process.wait()


def _pump(process: subprocess.Popen[str], lines: "queue.Queue[str | None]") -> None:
    assert process.stdout is not None
    for line in process.stdout:
        lines.put(line)
    lines.put(END)
