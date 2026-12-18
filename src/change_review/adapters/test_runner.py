"""Runs the project's test command (`just test` by default) as a child process (piece 4 step 1). Since M37 it hands
each line on as it comes, so the page can show a long run as it goes."""

import contextlib
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO

from change_review.core.errors import ActionRefused
from change_review.core.ports import CommandOutput

READER_GRACE = 5  # seconds to wait for the last output once the command ended or was killed


class SubprocessTestRunner:
    """The real `TestRunner`. A list of arguments, never a shell string: nothing in the settings goes to a shell."""

    __test__ = False  # its name has "Test" in it: tell pytest it is not a test class

    def run(
        self, command: list[str], folder: Path, timeout: int, on_line: Callable[[str], None] | None = None
    ) -> CommandOutput:
        """Steps:
        1. Start it in the folder, in a process group of its own; stderr goes into the same pipe as stdout, in order.
           Python tools are told not to hold their output back (PYTHONUNBUFFERED), so lines come as they are printed.
        2. A thread reads the output line by line, keeps it, and hands each line to `on_line`.
        3. Wait for the end. Not found or too slow -> ActionRefused with what to do; too slow also kills the group,
           so a test server it started doesn't stay.
        """
        # step 1
        started = time.monotonic()
        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        try:
            process = subprocess.Popen(
                command,
                cwd=folder,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                env=env,
                start_new_session=True,
            )
        except FileNotFoundError as error:
            raise ActionRefused(
                f"{command[0]} not found. Install it, or set test_command in change-review.toml."
            ) from error
        # step 2
        assert process.stdout is not None
        kept: list[str] = []
        reader = threading.Thread(target=_read_lines, args=[process.stdout, kept, on_line], daemon=True)
        reader.start()
        # step 3
        try:
            exit_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as error:
            _kill_group(process)
            reader.join(READER_GRACE)
            raise ActionRefused(
                f"The tests took longer than {timeout}s and were stopped. Raise test_timeout in change-review.toml."
            ) from error
        reader.join(READER_GRACE)
        return CommandOutput(exit_code=exit_code, output="".join(kept), seconds=time.monotonic() - started)


def _read_lines(stream: IO[str], kept: list[str], on_line: Callable[[str], None] | None) -> None:
    """Read until the pipe closes: keep each line as it is ("Compiling app\\n"), give it on without the newline."""
    for line in stream:
        kept.append(line)
        if on_line is not None:
            on_line(line.rstrip("\r\n"))
    stream.close()


def _kill_group(process: subprocess.Popen[str]) -> None:
    """Kill the command and what it started (its process group). Already gone -> nothing to do."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()
