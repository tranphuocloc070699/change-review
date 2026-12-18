"""Photos (M28): `check` saves each passing change as a commit on no branch, named `refs/change-review/NNN`.

`check` takes them (`take_photo`); `open` and `check` drop the ones left from before your last commit
(`drop_old_photos`); the page lists the ones on HEAD as choices (`actions/picks.py`).
"""

from pathlib import Path

from change_review.adapters.git_repo import GitRepo, Photo
from change_review.core.errors import AppError


def take_photo(project: Path, name: str) -> str:
    """Save the folder as photo `name` ("004") and say so: "photo 004". Old photos go first.

    Not a repo, or no commit yet -> AppError, with git's words: `check` turns it into a warning.
    """
    git = GitRepo(project)
    git.prefix()  # not a repo -> NotAGitRepo
    drop_old_photos(git)
    git.take_photo(name)
    return f"photo {name}"


def drop_old_photos(git: GitRepo) -> None:
    """Delete every photo whose parent is not HEAD: you committed or switched branch since, so it explains nothing
    that is still on disk. No commit yet -> nothing to drop."""
    try:
        head = git.commit_of("HEAD")
    except AppError:
        return
    for photo in git.photos():
        if photo.parent != head:
            git.drop_photo(photo.name)


def drop_all_photos(project: Path) -> list[str]:
    """`change-review off --all` (M28): every photo goes, and git forgets the worktrees of `.change-review/`.

    Not a repo -> nothing to do: []. Else one line: ["deleted 2 photos (refs/change-review/)"], or [] with none.
    """
    git = GitRepo(project)
    try:
        git.prefix()
    except AppError:
        return []
    photos = git.photos()
    for photo in photos:
        git.drop_photo(photo.name)
    git.prune_worktrees()  # the worktree folders were in .change-review/, which `off --all` deletes
    if not photos:
        return []
    word = "photo" if len(photos) == 1 else "photos"
    return [f"deleted {len(photos)} {word} (refs/change-review/)"]


def live_photos(git: GitRepo) -> list[Photo]:
    """The photos taken on HEAD, by number: [Photo("004"), Photo("005")]. No commit yet -> []."""
    try:
        head = git.commit_of("HEAD")
    except AppError:
        return []
    found: list[Photo] = []
    for photo in git.photos():
        if photo.parent == head:
            found.append(photo)
    return sorted(found, key=_by_number)


def _by_number(photo: Photo) -> str:
    return photo.name.zfill(9)  # "4" and "004" sort as numbers; "010" after "009"
