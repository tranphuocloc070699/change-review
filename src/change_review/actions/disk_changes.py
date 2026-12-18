"""Which changes on disk the page announces (M26, M27): the change's own files and its review file.

actions/events.py asks `watched_files` once per burst (git again, so a file the agent just added counts at once) and
`outside_changes` for what to announce. Everything else that changes in the after side only refetches.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from change_review.actions.review_context import ReviewContext, load_change
from change_review.core.errors import AppError

# "file": a file of the change (yours, or the agent's: the page can't tell); "review": the change's review file;
# "photo": `check` took a photo (M28), the path is its name, "004".
ChangeKind = Literal["file", "review", "photo"]


@dataclass(frozen=True)
class Watched:
    path: str  # what the page shows: "src/app/maven.py", or "docs/project-files/changes/005-x.review.json"
    kind: ChangeKind


def watched_files(context: ReviewContext) -> dict[Path, Watched]:
    """Every file whose change the page announces, by its resolved path on disk.

    A change that doesn't load right now (an agent is halfway through writing the review file) gives nothing; the
    next burst tries again.
    """
    try:
        change = load_change(context)
    except AppError:
        return {}
    watched: dict[Path, Watched] = {}
    for file in change.files:
        watched[context.after_path(file.path).resolve()] = Watched(file.path, "file")
    if change.review_file is not None and change.notes == "file":
        watched[context.after_path(change.review_file).resolve()] = Watched(change.review_file, "review")
    return watched


def fingerprint(path: Path) -> str | None:
    """What a file holds now, short: "9f86d081884c7d65"; None when there is no such file."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    except (FileNotFoundError, IsADirectoryError):
        return None


def fingerprints(watched: dict[Path, Watched]) -> dict[Path, str | None]:
    """What each watched file holds now: {".../src/app/maven.py": "9f86d081884c7d65", ".../src/app/old.py": None}."""
    return {watched_path: fingerprint(watched_path) for watched_path in watched}


def outside_changes(
    changed: set[Path],
    watched: dict[Path, Watched],
    seen: dict[Path, str | None],
) -> list[Watched]:
    """The watched files in `changed` whose bytes are new, sorted by path then kind. `seen` holds what each file held
    at the last look; this updates it.

    Steps:
    1. Skip a path nobody watches ("x.tmp", a file the change doesn't touch).
    2. Skip a file whose bytes didn't change: a `touch`, or the OS telling about a file made just before the watch
       started (macOS does).
    """
    found: list[Watched] = []
    for changed_path in changed:
        # step 1
        key = changed_path.resolve()
        if key not in watched:
            continue
        # step 2
        now = fingerprint(key)
        if key in seen and seen[key] == now:
            continue
        seen[key] = now
        if watched[key] not in found:
            found.append(watched[key])
    return sorted(found, key=_by_path)


def new_photos(changed: set[Path], refs: Path, seen: dict[Path, str | None]) -> list[Watched]:
    """The photos `check` took or took again in this burst (M28): a file "refs/change-review/004" with a new commit
    id in it. A dropped photo is no news. `seen` holds what each ref file held at the last look; this updates it."""
    found: list[Watched] = []
    photos = refs / "change-review"  # ".../.git/refs/change-review"
    for changed_path in changed:
        if changed_path.parent != photos or not changed_path.name.isdigit():
            continue  # a branch moved, or "004.lock": refetch only
        now = fingerprint(changed_path)
        if now is None or seen.get(changed_path) == now:
            continue
        seen[changed_path] = now
        found.append(Watched(changed_path.name, "photo"))
    return sorted(found, key=_by_path)


def _by_path(watched: Watched) -> tuple[str, str]:
    return (watched.path, watched.kind)
