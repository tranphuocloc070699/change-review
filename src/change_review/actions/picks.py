"""The page's change picker (M28): which part of your work the page shows, and the choice in use.

`change-review open` shows your work. Once `check` has taken photos, the work splits into choices, newest first:

    "new"  Unchecked              newest photo  -> the folder      (only when the folder moved on since that photo)
    "005"  005 · Add later        photo 004     -> photo 005       (photo 005 checked out in a worktree)
    "004"  004 · Find tests       HEAD          -> photo 004
    "all"  All my changes         base          -> the folder      (the source `open` made)

The page draws them as a rail, top to bottom (M32); each choice also gives its title, a line under it and its range.

`commit` and `branch` have one choice, "all"; or, when they hold two or more review files, one choice per review
(M40): "009", "008", ... Each shows the whole diff, with its own title, notes, questions and diagram.

The server keeps one `Picks`; every request asks it for the context of the choice in use (`current`), so a photo taken
or dropped meanwhile shows on the next request.
"""

import threading
from dataclasses import dataclass, replace
from pathlib import Path

from pydantic import BaseModel

from change_review.actions.photos import live_photos
from change_review.actions.review_context import ReviewContext
from change_review.adapters.git_repo import NOW_INDEX, Photo
from change_review.adapters.review_store import load_review_text
from change_review.core.errors import AppError, PickNotFound
from change_review.core.source import REVIEW_SUFFIX, DiffSource, review_file_of, review_files_of

PHOTO_WORKTREE = ".change-review/worktrees/photo"  # one worktree for every photo; a pick moves it


class PickView(BaseModel):
    id: str  # "005", "new", "all"
    label: str  # "005 · Add later": the row's accessible name
    title: str  # "Add later" (M32): the row's text after its avatar
    line: str | None  # "changed after photo 005", "everything since your last commit"; None for a photo
    range: str  # "004 → 005", "005 → now", "commit → 004", "commit → now": the picker button's text


class PicksView(BaseModel):
    picks: list[PickView]  # newest first; the page shows the picker only when there are two or more
    current: str  # "005"


@dataclass(frozen=True)
class _Choice:
    id: str  # "005"
    label: str  # "005 · Add later"
    title: str  # "Add later"
    line: str | None  # "changed after photo 005"
    range: str  # "004 → 005"
    source: DiffSource
    photo: str | None  # the photo's commit, checked out to read its files; None = read the folder
    review_file: str | None = None  # "docs/project-files/changes/008-chat.review.json": this choice's review (M40)


class Picks:
    """One per server. The lock keeps two requests from moving the photo worktree at the same time."""

    def __init__(self, start: ReviewContext) -> None:
        self.start = start  # what `open`, `commit` or `branch` made: the "all" choice
        self._lock = threading.Lock()
        self._titles: dict[tuple[str, str], str | None] = {}  # (base, photo) -> its review's title; photos never change
        self._reviews: list[_Choice] | None = None  # a commit's or a branch's reviews, once asked (M40)
        self._shown = start
        self._picked = self._default(self._choices())  # the newest photo when the server starts, else "all"

    def current(self) -> ReviewContext:
        """The context of the choice in use. A choice that is gone (photo dropped, folder back to the newest photo)
        falls back to the default."""
        with self._lock:
            return self._settle(self._choices())

    def view(self) -> PicksView:
        with self._lock:
            choices = self._choices()
            self._settle(choices)
            picks = [_view(choice) for choice in choices]
            return PicksView(picks=picks, current=self._picked)

    def pick(self, choice_id: str) -> PicksView:
        """Use another choice: "004". Unknown -> PickNotFound (404)."""
        with self._lock:
            choices = self._choices()
            if _find(choices, choice_id) is None:
                raise PickNotFound(f"No choice '{choice_id}': the photos may have changed, reload the page.")
            self._picked = choice_id
        return self.view()

    def _choices(self) -> list[_Choice]:
        """Steps:
        1. `commit` and `branch`: one choice per review file, or just the start source. No photo yet: the start source.
        2. One choice per photo, each against the one before it (the first one against HEAD, its parent).
        3. "Not checked yet" when the folder is not the newest photo any more; "all" last.
        """
        # step 1
        start = self.start.source
        everything = _everything(start)
        if start.kind != "work":
            return self._review_choices() or [everything]
        git = self.start.git
        photos = live_photos(git)
        if not photos:
            return [everything]
        # step 2
        found: list[_Choice] = []
        base = photos[0].parent  # HEAD
        before = "commit"  # the range's start: the photo before, or your last commit
        for photo in photos:
            found.append(self._photo_choice(photo, base, before))
            base = photo.commit
            before = photo.name
        found.reverse()  # newest first
        # step 3
        newest = photos[-1]
        if git.folder_tree(NOW_INDEX) != git.tree_of(newest.commit):
            line = f"changed after photo {newest.name}"
            source = DiffSource(kind="work", base=newest.commit, head=None, label=f"Unchecked: {line}", name=start.name)
            unchecked = _Choice(
                id="new",
                label="Unchecked",
                title="Unchecked",
                line=line,
                range=f"{newest.name} → now",
                source=source,
                photo=None,
            )
            found.insert(0, unchecked)
        return [*found, everything]

    def _review_choices(self) -> list[_Choice]:
        """One choice per review file of a commit or a branch, newest first (M40); [] when it has fewer than two. The
        two sides are commits, so git is asked once."""
        if self._reviews is not None:
            return self._reviews
        source = self.start.source
        changed = self.start.git.changed_files(source.base, source.head)
        paths = review_files_of(changed, self.start.settings.notes_dir)
        found: list[_Choice] = []
        if len(paths) >= 2:
            taken: set[str] = set()
            for place, path in enumerate(paths, start=1):
                choice = self._review_choice(path, f"review {place} of {len(paths)}")
                if choice.id in taken:  # two coworkers both wrote an 005: the second goes by its file's name
                    choice = replace(choice, id=path.rsplit("/", 1)[-1].removesuffix(REVIEW_SUFFIX))
                taken.add(choice.id)
                found.append(choice)
        self._reviews = found
        return found

    def _review_choice(self, path: str, place: str) -> _Choice:
        number = path.rsplit("/", 1)[-1].split("-", 1)[0]  # "008"
        file = self.start.after_path(path)
        title = _title_of(file.read_bytes()) if file.is_file() else None
        return _Choice(
            id=number,
            label=number if title is None else f"{number} · {title}",  # "008 · Chat with any AI"
            title=title or f"Review {number}",
            line=None,
            range=place,  # "review 2 of 9"
            source=self.start.source,
            photo=None,
            review_file=path,
        )

    def _photo_choice(self, photo: Photo, base: str, before: str) -> _Choice:
        title = self._title(base, photo)
        label = photo.name if title is None else f"{photo.name} · {title}"  # "005 · Add later"
        source = DiffSource(kind="photo", base=base, head=photo.commit, label=f"Change {photo.name}", name="work")
        return _Choice(
            id=photo.name,
            label=label,
            title=title or f"Photo {photo.name}",
            line=None,
            range=f"{before} → {photo.name}",  # "004 → 005"
            source=source,
            photo=photo.commit,
        )

    def _title(self, base: str, photo: Photo) -> str | None:
        """The title of the review file this photo adds or changes; None when it has none, or a broken one."""
        key = (base, photo.commit)
        if key not in self._titles:
            git = self.start.git
            review_file = review_file_of(git.changed_files(base, photo.commit), self.start.settings.notes_dir)
            text = None if review_file is None else git.show(photo.commit, review_file)
            self._titles[key] = None if text is None else _title_of(text)
        return self._titles[key]

    def _settle(self, choices: list[_Choice]) -> ReviewContext:
        """Make the picked choice's context, unless the one in use already is it. Call with the lock held."""
        choice = _find(choices, self._picked)
        if choice is None:
            self._picked = self._default(choices)
            choice = _find(choices, self._picked)
        assert choice is not None  # the default is always one of the choices
        if self._shown.source == choice.source and self._shown.review_file == choice.review_file:
            return self._shown
        after = self.start.after
        if choice.photo is not None:
            after = self._check_out(choice.photo)
        key = choice.id if choice.photo is None else f"photo-{choice.id}"  # "all", "new", "009", "photo-005"
        self._shown = replace(self.start, source=choice.source, after=after, choice=key, review_file=choice.review_file)
        return self._shown

    def _check_out(self, commit: str) -> Path:
        """Put the photo in its worktree; its files are read from there: ".../worktrees/photo/" + the project's
        prefix."""
        git = self.start.git
        folder = self.start.project / PHOTO_WORKTREE
        git.put_worktree(folder, commit)
        return folder / git.prefix()

    def _default(self, choices: list[_Choice]) -> str:
        for choice in choices:
            if choice.photo is not None or choice.review_file is not None:
                return choice.id  # the newest photo or review: the choices are newest first
        return "all"


def _find(choices: list[_Choice], choice_id: str) -> _Choice | None:
    for choice in choices:
        if choice.id == choice_id:
            return choice
    return None


def _view(choice: _Choice) -> PickView:
    return PickView(id=choice.id, label=choice.label, title=choice.title, line=choice.line, range=choice.range)


def _everything(source: DiffSource) -> _Choice:
    """ "All my changes" for your work: since your last commit (`--base main`: since main); a commit's or a branch's
    own label."""
    if source.kind != "work":
        return _Choice(
            id="all", label=source.label, title=source.label, line=None, range=source.label, source=source, photo=None
        )
    since = "your last commit" if source.base == "HEAD" else source.base  # "main"
    start = "commit" if source.base == "HEAD" else source.base
    return _Choice(
        id="all",
        label="All my changes",
        title="All my changes",
        line=f"everything since {since}",
        range=f"{start} → now",
        source=source,
        photo=None,
    )


def _title_of(text: bytes) -> str | None:
    try:
        return load_review_text(text, "review.json").title
    except AppError:
        return None
