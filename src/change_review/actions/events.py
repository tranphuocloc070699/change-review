"""Tell every open page that something changed, over Server-Sent Events (PLAN 2.4).

`EventHub` keeps one queue per open page. The watcher (and later the test run and Done) publish an event name; each page
gets it on `GET /api/events` and refetches. Events carry no data: the page always asks `GET /api/review` again, so there
is one way to get state.
"""

import asyncio
from collections.abc import AsyncIterator

from change_review.actions.review_context import ReviewContext
from change_review.adapters.watcher import watch_folders

PING_SECONDS = 15  # a comment line this often keeps proxies and the browser from closing a quiet stream
RETRY_MS = 2000  # how long the browser waits before it reconnects


class EventHub:
    """One queue per subscriber. `publish` may be called from any thread (a test run runs in a worker thread, M6)."""

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue[str]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the server's event loop: queues belong to it, so other threads hand events over to it."""
        self._loop = loop

    def subscribe(self) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue()
        self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        self._queues.discard(queue)

    def publish(self, event: str) -> None:
        """Send `event` ("review-changed") to every subscriber. Does nothing before `start` (no page can listen yet)."""
        if self._loop is None or self._loop.is_closed():
            return
        self._loop.call_soon_threadsafe(self._put_all, event)

    def _put_all(self, event: str) -> None:
        for queue in self._queues:
            queue.put_nowait(event)


async def event_stream(hub: EventHub) -> AsyncIterator[str]:
    """The text of one page's event stream: a retry line, then one block per event, and a ping when it is quiet.

    Steps:
    1. Subscribe; tell the browser how long to wait before it reconnects.
    2. Wait for the next event; send it, or a ping comment after 15 quiet seconds.
    3. When the page goes away (the server cancels this generator), unsubscribe.
    """
    # step 1
    queue = hub.subscribe()
    try:
        yield f"retry: {RETRY_MS}\n\n"
        while True:
            # step 2
            try:
                event = await asyncio.wait_for(queue.get(), timeout=PING_SECONDS)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            # An event with no data line is never delivered (HTML spec, "dispatch the event"), so the name goes in data.
            yield f"event: {event}\ndata: {event}\n\n"
    finally:
        # step 3
        hub.unsubscribe(queue)


async def watch_review_files(context: ReviewContext, hub: EventHub, stop: asyncio.Event) -> None:
    """Publish "review-changed" whenever the notes folder or project-files changes, until `stop` is set."""
    project = context.project
    folders = [project / context.settings.notes_dir, project / context.settings.ai_dir]

    def changed() -> None:
        hub.publish("review-changed")

    await watch_folders(folders, changed, stop)
