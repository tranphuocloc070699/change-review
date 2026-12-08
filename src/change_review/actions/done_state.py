"""Done as a signal to the waiting agent, for this process only (PLAN M7).

The report itself is kept in review.json (`done`, M9), so a restart still shows it. What stays in memory is about this
run of `change-review open`: `wait` is True for `open --wait`, and `sent` wakes the thread that stops the server.
"""

import threading


class DoneState:
    def __init__(self) -> None:
        self.wait = False  # `open --wait`: set by begin_wait (actions/done.py) before the server serves
        self.sent = threading.Event()  # set by Done; in wait mode server.py stops the server on it
