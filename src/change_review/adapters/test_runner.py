"""Runs the project's test command (`just test` by default) as a child process (piece 4 step 1)."""

import subprocess
import time
from pathlib import Path

from change_review.core.errors import ActionRefused
from change_review.core.ports import CommandOutput


class SubprocessTestRunner:
    """The real `TestRunner`. A list of arguments, never a shell string: nothing in the settings goes to a shell."""

    __test__ = False  # its name has "Test" in it: tell pytest it is not a test class

    def run(self, command: list[str], folder: Path, timeout: int) -> CommandOutput:
        """Steps:
        1. Run it in the project folder; stderr goes into the same text as stdout, in order.
        2. Not found or too slow -> ActionRefused with what to do.
        """
        # step 1
        started = time.monotonic()
        try:
            done = subprocess.run(
                command,
                cwd=folder,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=timeout,
                check=False,
            )
        # step 2
        except FileNotFoundError as error:
            raise ActionRefused(
                f"{command[0]} not found. Install it, or set test_command in change-review.toml."
            ) from error
        except subprocess.TimeoutExpired as error:
            raise ActionRefused(
                f"The tests took longer than {timeout}s and were stopped. Raise test_timeout in change-review.toml."
            ) from error
        return CommandOutput(exit_code=done.returncode, output=done.stdout, seconds=time.monotonic() - started)
