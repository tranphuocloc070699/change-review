"""Tell every open page that something changed, over Server-Sent Events (PLAN 2.4).

`EventHub` keeps one queue per open page. The watcher (and the test run) publish an event name; each page gets
it on `GET /api/events` and refetches: the page always asks `GET /api/review` again, so there is one way to get state.
Since M26 the watcher also sends `files-changed` with what changed outside the page, and the hub keeps the last 10 for
`GET /api/changes`, so a page that reloads still has them.
"""

import asyncio
import threading
from collections import deque
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from change_review.actions.disk_changes import (
    ChangeKind,
    fingerprint,
    fingerprints,
    new_photos,
    outside_changes,
    watched_files,
)
from change_review.actions.review_context import ReviewContext
from change_review.adapters.watcher import watch_tree

PING_SECONDS = 15  # a comment line this often keeps proxies and the browser from closing a quiet stream
RETRY_MS = 2000  # how long the browser waits before it reconnects
KEPT_CHANGES = 10  # how many outside changes GET /api/changes gives back (M26)
MERGE_SECONDS = 0.2  # watchfiles batches within this time are one burst (M26)


class FileChange(BaseModel):
    """One file that changed outside the page (M26). One burst of changes shares its `id` and `time`."""

    id: int  # 3: the 3rd burst since the server started
    time: datetime  # "2026-12-11T03:42:15.120Z": the page shows it in local time, "10:42:15"
    path: str  # "src/app/maven.py"
    kind: ChangeKind  # "file"


class ChangesView(BaseModel):
    changes: list[FileChange]  # newest first


@dataclass(frozen=True)
class HubEvent:
    name: str  # "review-changed", "files-changed"
    data: str  # the SSE data line: the name again, or a ChangesView as JSON for "files-changed"


class EventHub:
    """One queue per subscriber. `publish` may be called from any thread (a test run runs in a worker thread, M6)."""

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue[HubEvent]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._recent: deque[FileChange] = deque(maxlen=KEPT_CHANGES)  # oldest first
        self._bursts = 0
        self._recent_lock = threading.Lock()  # GET /api/changes reads from a worker thread

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the server's event loop: queues belong to it, so other threads hand events over to it."""
        self._loop = loop

    def subscribe(self) -> asyncio.Queue[HubEvent]:
        queue: asyncio.Queue[HubEvent] = asyncio.Queue()
        self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[HubEvent]) -> None:
        self._queues.discard(queue)

    def publish(self, name: str, data: str | None = None) -> None:
        """Send `name` ("review-changed") to every subscriber. Does nothing before `start` (no page can listen yet).

        An event with no data line is never delivered (HTML spec, "dispatch the event"), so without data the name
        goes in it.
        """
        if self._loop is None or self._loop.is_closed():
            return
        event = HubEvent(name=name, data=data if data is not None else name)
        self._loop.call_soon_threadsafe(self._put_all, event)

    def announce(self, changed: list[tuple[str, ChangeKind]]) -> None:
        """Keep one burst of outside changes and send it as `files-changed` (M26).

        Steps:
        1. Give the burst the next id and the time now: [("src/app/maven.py", "file")] -> FileChange rows.
        2. Keep it with the others (the last 10 rows).
        3. Send the burst, newest first like GET /api/changes.
        """
        # step 1
        with self._recent_lock:
            self._bursts += 1
            now = datetime.now(UTC)
            burst = [FileChange(id=self._bursts, time=now, path=path, kind=kind) for path, kind in changed]
            # step 2
            self._recent.extend(burst)
        # step 3
        self.publish("files-changed", ChangesView(changes=list(reversed(burst))).model_dump_json())

    def recent(self) -> ChangesView:
        """The last 10 outside changes, newest first."""
        with self._recent_lock:
            return ChangesView(changes=list(reversed(self._recent)))

    def _put_all(self, event: HubEvent) -> None:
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
            yield f"event: {event.name}\ndata: {event.data}\n\n"
    finally:
        # step 3
        hub.unsubscribe(queue)


async def watch_review_files(
    context: ReviewContext,
    hub: EventHub,
    stop: asyncio.Event,
    shown: Callable[[], ReviewContext] | None = None,
) -> None:
    """Publish "review-changed" on every burst of changes in the after side or in git's refs, and announce the change's
    files whose text changed and the photos `check` took, until `stop` is set (M26, M27, M28).

    `context` is what the server started with: its after side is the folder to watch. `shown` gives the choice the page
    shows now (M28), whose files are the ones announced; without it, `context` is.

    Steps:
    1. Note what each of the change's files holds now, and each photo: only a new text is news.
    2. Watch the after side's whole tree (no `.git`, `node_modules`, ...) and git's `refs` folder (a photo, a commit);
       what comes within MERGE_SECONDS is one burst.
    3. On each burst: refetch, then ask git again which files are the change's, and announce the ones that changed
       and the new photos.
    """
    current = shown or _same(context)
    refs = context.git.refs_folder()  # ".../.git/refs"
    # step 1
    seen = fingerprints(watched_files(current()))
    for photo in (refs / "change-review").glob("*"):
        seen[photo] = fingerprint(photo)
    # step 2
    loop = asyncio.get_running_loop()
    pending: set[Path] = set()

    def changed(paths: set[Path]) -> None:
        if not pending:
            loop.call_later(MERGE_SECONDS, send)
        pending.update(paths)

    # step 3
    def send() -> None:
        burst = set(pending)
        pending.clear()
        hub.publish("review-changed")
        found = [*new_photos(burst, refs, seen), *outside_changes(burst, watched_files(current()), seen)]
        if found:
            hub.announce([(watched.path, watched.kind) for watched in found])

    await asyncio.gather(watch_tree(context.after, changed, stop), watch_tree(refs, changed, stop))


def _same(context: ReviewContext) -> Callable[[], ReviewContext]:
    def same() -> ReviewContext:
        return context

    return same
