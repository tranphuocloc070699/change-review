"""The test runs of this session (piece 4, M27): one at a time, the last result, and (M37) the lines of the run going
on, so the page can show it as it goes.

All of it lives in memory: a restart ends any run and forgets the result. Since M27 nothing is written into
review.json, which only the agent writes.
"""

import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime

from change_review.core.run_summary import KEEP_LINES, RunLive, RunResult

OUTPUT_GAP = 0.25  # seconds: the page hears "run-output" at most 4 times a second (M37)


class TestRuns:
    __test__ = False  # its name starts with "Test": tell pytest it is not a test class

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.last: RunResult | None = None  # the last finished run; None before the first
        # M37: the run going on (or the last one). The runner's reader thread adds lines while a page reads them.
        self._live_lock = threading.Lock()
        self._command: list[str] = []
        self._folder = "."
        self._started_at: str | None = None
        self._lines: deque[str] = deque(maxlen=KEEP_LINES)

    def start(self) -> bool:
        """Take the run without waiting. False when a run is going on. A run that starts has no lines yet (M37)."""
        if not self._lock.acquire(blocking=False):
            return False
        with self._live_lock:
            self._command = []
            self._folder = "."
            self._started_at = datetime.now(UTC).isoformat(timespec="milliseconds")
            self._lines.clear()
        return True

    def finish(self) -> None:
        self._lock.release()

    @property
    def running(self) -> bool:
        return self._lock.locked()

    def runs_now(self, command: list[str], folder: str) -> None:
        """What runs, once it is known: ["cargo", "test"] in "src-tauri"."""
        with self._live_lock:
            self._command = command
            self._folder = folder

    def add_line(self, line: str) -> None:
        """One more line of output: "Compiling tauri v2.1.0". Only the last 300 are kept."""
        with self._live_lock:
            self._lines.append(line)

    def live(self) -> RunLive:
        with self._live_lock:
            return RunLive(
                command=self._command,
                folder=self._folder,
                started_at=self._started_at,
                lines=list(self._lines),
            )


class Throttle:
    """Calls `send` at most once per `gap` seconds (M37). A call inside the gap is sent when the gap ends, so the last
    line of a burst is never held back until the next line comes (cargo can be quiet for a minute)."""

    def __init__(self, send: Callable[[], None], gap: float = OUTPUT_GAP) -> None:
        self._send = send
        self._gap = gap
        self._lock = threading.Lock()
        self._last = 0.0  # time.monotonic() of the last send
        self._timer: threading.Timer | None = None  # a send that is due at the end of the gap

    def __call__(self) -> None:
        """Steps:
        1. A send is already due: it will carry this one too.
        2. The gap has passed: send now. Else send when it ends.
        """
        with self._lock:
            # step 1
            if self._timer is not None:
                return
            # step 2
            wait = self._last + self._gap - time.monotonic()
            if wait > 0:
                self._timer = threading.Timer(wait, self._fire)
                self._timer.daemon = True
                self._timer.start()
                return
            self._last = time.monotonic()
        self._send()

    def cancel(self) -> None:
        """Drop a send that is due: the run ended, and "run-finished" makes the page read everything again."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def _fire(self) -> None:
        with self._lock:
            if self._timer is None:
                return  # cancelled while it waited for the lock
            self._timer = None
            self._last = time.monotonic()
        self._send()
