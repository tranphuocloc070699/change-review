"""The real `Terminal` (M13): a command in a pseudo-terminal (pty), so an agent like `claude` sees a real terminal:
colors, its own keys, the window size.

macOS and Linux only (`os.openpty`). The child gets its own session (`start_new_session`) and makes the pty its
controlling terminal before it becomes the command (`_TAKE_TTY`), so Ctrl+C and job control work as in a terminal app.
"""

import contextlib
import os
import select
import shutil
import signal
import struct
import subprocess
import sys
import termios
import threading
from fcntl import ioctl
from pathlib import Path

from change_review.core.errors import ActionRefused

# Run in the child first: take the pty (fd 0) as the controlling terminal, then become the command (same pid).
# A small exec helper instead of `preexec_fn`, which the subprocess docs call unsafe in a program with threads.
_TAKE_TTY = "import fcntl, os, sys, termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0); os.execvp(sys.argv[1], sys.argv[1:])"
POLL = 0.2  # seconds: how often a waiting read looks again whether the session was closed
STOP_GRACE = 2.0  # seconds between SIGHUP and SIGKILL on close


class PtyTerminal:
    def start(self, command: list[str], folder: Path, rows: int, cols: int) -> "PtySession":
        """Steps:
        1. Check the command exists, so a missing tool is a clear refusal, not a traceback in the terminal.
        2. Open a pty, set its size, and start the command on its "slave" side, in the project folder.
        3. Keep only the "master" side: what the command writes comes out of it; what we write goes in as keys.
        """
        # step 1
        if shutil.which(command[0]) is None:
            raise ActionRefused(f"{command[0]} not found. Install it, or set [terminal] command in change-review.toml.")
        # step 2
        master, slave = os.openpty()
        _set_size(slave, rows, cols)
        env = {**os.environ, "TERM": "xterm-256color"}
        process = subprocess.Popen(
            [sys.executable, "-c", _TAKE_TTY, *command],
            cwd=folder,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=env,
            start_new_session=True,
            close_fds=True,
        )
        # step 3
        os.close(slave)
        return PtySession(master, process)


class PtySession:
    def __init__(self, master: int, process: subprocess.Popen[bytes]) -> None:
        self.master = master  # the pty's master side: 12
        self.process = process
        self._closed = threading.Event()
        self._lock = threading.Lock()

    def read(self) -> bytes:
        """Wait for output in small steps, so `close` from another thread ends the wait within POLL seconds."""
        while not self._closed.is_set():
            try:
                ready, _, _ = select.select([self.master], [], [], POLL)
            except (OSError, ValueError):
                return b""  # the fd was closed under us
            if not ready:
                continue
            try:
                return os.read(self.master, 65536)
            except OSError:
                return b""  # EIO: the command ended and the pty's other side is gone
        return b""

    def write(self, data: bytes) -> None:
        if not self._closed.is_set():
            os.write(self.master, data)

    def resize(self, rows: int, cols: int) -> None:
        """The kernel tells the command with SIGWINCH; a full-screen agent redraws."""
        if not self._closed.is_set():
            _set_size(self.master, rows, cols)

    def wait(self) -> int:
        return self.process.wait()

    def close(self) -> None:
        """Steps:
        1. Only once (the route may call it from both ends).
        2. SIGHUP to the command's whole group (what a terminal app sends when its window closes); SIGKILL if it is
           still there after STOP_GRACE seconds.
        3. Close the master side.
        """
        # step 1
        with self._lock:
            if self._closed.is_set():
                return
            self._closed.set()
        # step 2
        _signal_group(self.process.pid, signal.SIGHUP)
        try:
            self.process.wait(timeout=STOP_GRACE)
        except subprocess.TimeoutExpired:
            _signal_group(self.process.pid, signal.SIGKILL)
            self.process.wait()
        # step 3
        os.close(self.master)


def _set_size(fd: int, rows: int, cols: int) -> None:
    ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


def _signal_group(pid: int, sig: signal.Signals) -> None:
    # ProcessLookupError: it ended by itself. The child leads its own session, so its group id is its pid.
    with contextlib.suppress(ProcessLookupError):
        os.killpg(pid, sig)
