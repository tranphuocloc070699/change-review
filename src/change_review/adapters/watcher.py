"""Watch a folder tree on disk and call back when a file in it changes (PLAN 2.4, M27).

Used by actions/events.py: when an agent edits a file or writes its review file, the page must refetch, and say what
changed (M26). watchfiles groups the changes of one burst (debounce), so one save gives one call, not five.
Folders that only tools write (`.git`, `node_modules`, `.change-review`, build output) are left out, so a test run or
a build doesn't make the page refetch on every file it writes.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path

from watchfiles import Change, DefaultFilter, awatch

DEBOUNCE_MS = 150  # changes closer than this count as one
SKIPPED_FOLDERS = {
    *DefaultFilter.ignore_dirs,  # ".git", "__pycache__", "node_modules", ".venv", ".pytest_cache", ...
    ".change-review",  # the worktrees, the chat, the answers
    "target",  # Maven
    "build",  # Gradle, many others
    "dist",
    ".gradle",
    ".next",
    "coverage",
}


class _TreeFilter(DefaultFilter):
    """watchfiles' own filter for file names (`*.swp`, `~` files), but folders are checked only below `root`: a
    worktree in `.change-review/worktrees/x` must still be watched itself."""

    def __init__(self, root: Path) -> None:
        super().__init__()
        self.root = root

    def __call__(self, change: Change, path: str) -> bool:
        try:
            parts = Path(path).relative_to(self.root).parts  # ("src", "app", "maven.py")
        except ValueError:
            return False
        for part in parts:  # the folder itself too: making "node_modules" is an event of its own
            if part in SKIPPED_FOLDERS:
                return False
        if not parts:
            return False
        return super().__call__(change, parts[-1])  # the name only: "maven.py.swp" -> False


async def watch_tree(root: Path, on_change: Callable[[set[Path]], None], stop: asyncio.Event) -> None:
    """Call `on_change(paths)` once per burst of changes under `root`, until `stop` is set.

    Steps:
    1. A missing folder -> wait for `stop` (watchfiles refuses a missing one).
    2. Wait for changes; each batch from watchfiles is one burst: {Path(".../src/app/maven.py")}.
    """
    # step 1
    if not root.is_dir():
        await stop.wait()
        return
    # step 2
    root = root.resolve()
    tree_filter = _TreeFilter(root)
    async for changes in awatch(root, watch_filter=tree_filter, debounce=DEBOUNCE_MS, step=50, stop_event=stop):
        paths = {Path(changed_path) for _kind, changed_path in changes}
        on_change(paths)
