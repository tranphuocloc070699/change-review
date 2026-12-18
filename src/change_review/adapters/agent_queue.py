"""The output of a running agent, whatever its kind (M34): pieces go into a queue from the agent's own thread, and the
chat reads them as they come, until the end, a Stop, or the timeout.

Used by the three agents of `adapters/chat_agent.py`, `acp_agent.py` and `api_agent.py`.
"""

import queue
import threading
import time
from collections.abc import Callable, Iterator

from change_review.core.ports import timeout_note

END = None  # what goes in the queue when the agent's output ends


class QueuedOutput:
    """The real `AgentOutput` (M34). The agent's thread calls `put` and `end`; `halt` is how to end the agent itself."""

    def __init__(self, timeout: int, halt: Callable[[], None]) -> None:
        self._pieces: queue.Queue[str | None] = queue.Queue()
        self._timeout = timeout
        self._halt = halt  # kills the process, or closes the API stream
        self._stopped = threading.Event()

    def put(self, text: str) -> None:
        """A piece of the answer: "Hel"."""
        if text != "":
            self._pieces.put(text)

    def end(self) -> None:
        self._pieces.put(END)

    def __iter__(self) -> Iterator[str]:
        return self._read()

    def stop(self) -> None:
        """End the agent now, from any thread: the loop over the pieces ends at once, even when the agent is quiet."""
        self._stopped.set()
        self._pieces.put(END)
        self._halt()

    def _read(self) -> Iterator[str]:
        """Each piece as soon as it comes; past the deadline, stop the agent and say so."""
        deadline = time.monotonic() + self._timeout
        try:
            while True:
                left = deadline - time.monotonic()
                try:
                    piece = self._pieces.get(timeout=max(left, 0))
                except queue.Empty:
                    self._halt()
                    yield timeout_note(self._timeout)
                    return
                if piece is None or self._stopped.is_set():  # END, or Stop
                    return
                yield piece
        finally:
            self._halt()  # ended, stopped, or the page went away mid-answer: the agent must not run on
