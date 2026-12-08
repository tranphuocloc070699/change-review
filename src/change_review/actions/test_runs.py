"""Whether a test run is going on in this session: one run at a time (piece 4).

Only the lock lives in memory: a restart ends any run. The last result is kept in review.json (`last_run`, M9).
"""

import threading


class TestRuns:
    __test__ = False  # its name starts with "Test": tell pytest it is not a test class

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def start(self) -> bool:
        """Take the run without waiting. False when a run is going on."""
        return self._lock.acquire(blocking=False)

    def finish(self) -> None:
        self._lock.release()

    @property
    def running(self) -> bool:
        return self._lock.locked()
