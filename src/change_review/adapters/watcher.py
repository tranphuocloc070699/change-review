"""Watch folders on disk and call back when a file in them changes (PLAN 2.4).

Used by actions/events.py: when an agent writes review.json or a file in project-files, the page must refetch.
watchfiles groups the changes of one burst (debounce), so one save gives one call, not five.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path

from watchfiles import awatch

DEBOUNCE_MS = 150  # changes closer than this count as one


async def watch_folders(folders: list[Path], on_change: Callable[[], None], stop: asyncio.Event) -> None:
    """Call `on_change()` once per burst of changes in `folders`, until `stop` is set.

    Steps:
    1. Keep only the folders that exist (watchfiles refuses a missing one).
    2. Wait for changes; each batch from watchfiles is one burst.
    """
    # step 1
    existing = [folder for folder in folders if folder.is_dir()]
    if not existing:
        await stop.wait()
        return
    # step 2
    async for _changes in awatch(*existing, debounce=DEBOUNCE_MS, step=50, stop_event=stop):
        on_change()
