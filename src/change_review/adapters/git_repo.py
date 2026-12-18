"""Every git command change-review runs (M21, M27, M28): what changed, a file at a commit, refs, fetch, the worktree,
the photos.

Paths git gives back are from the project folder (`--relative`, `./` in `git show`), so a project in a subfolder of a
bigger repo gets only its own files, as project paths. The output is the porcelain or `-z` form, made for scripts.

A tree of the folder as it is now (M28) is made with a private index file (`GIT_INDEX_FILE`), never `.git/index`, so
`git status` and your staged files don't change.
"""

import os
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

from change_review.core.errors import GitFailed, NotAGitRepo, RefNotFound
from change_review.core.source import ChangedFile, FileKind

_KINDS: dict[str, FileKind] = {"A": "new", "M": "changed", "D": "deleted", "T": "changed"}
STATE = ".change-review"  # our own folder in the project: never part of a tree we make
NOW_INDEX = f"{STATE}/now.index"  # the server's private index: "the folder now" for on-disk diffs
PHOTO_INDEX = f"{STATE}/photo.index"  # `check`'s private index: the photo it takes
PHOTOS = "refs/change-review/"  # "refs/change-review/005": a photo's hidden name
# The photos are change-review's, not yours: they never carry your name or need your signing key.
_PHOTO_AUTHOR = {
    "GIT_AUTHOR_NAME": "change-review",
    "GIT_AUTHOR_EMAIL": "change-review@localhost",
    "GIT_COMMITTER_NAME": "change-review",
    "GIT_COMMITTER_EMAIL": "change-review@localhost",
}
_INDEX_LOCK = threading.Lock()  # the server asks for "the folder now" from several request threads at once


@dataclass(frozen=True)
class Photo:
    name: str  # "005"
    commit: str  # "78d5fc5...": the photo
    parent: str  # "a1b2c3d...": HEAD when it was taken


class GitRepo:
    def __init__(self, project: Path) -> None:
        self.project = project  # "/work/test-manager", or "/work/monorepo/pkg"

    def prefix(self) -> str:
        """Where the project sits in its repo: "" at the root, "pkg/" in a subfolder. Not a repo -> NotAGitRepo."""
        done = _run(["rev-parse", "--show-prefix"], self.project)
        if done.returncode != 0:
            raise NotAGitRepo(f"{self.project} is not in a git repo: change-review reads the changes from git.")
        return done.stdout.strip()  # "pkg/"

    def commit_of(self, ref: str) -> str:
        """The commit a ref points at: "feature" -> "9f2c1e...". Unknown -> RefNotFound; a repo with no commit yet
        says so, since there is nothing to fetch."""
        done = _run(["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], self.project)
        if done.returncode != 0 and not self._has_commit():
            raise RefNotFound("This repo has no commit yet. Commit your files first (git add -A, then git commit).")
        if done.returncode != 0:
            raise RefNotFound(f"No branch or commit '{ref}' in this repo. Fetch it first, or check the name.")
        return done.stdout.strip()

    def _has_commit(self) -> bool:
        """False in a new repo: `git init` done, nothing committed, so HEAD points at no commit."""
        return _run(["rev-parse", "--verify", "--quiet", "HEAD"], self.project).returncode == 0

    def parent_of(self, commit: str) -> str:
        """The commit before `commit`; a first commit has none, so it gets the empty tree (every file is new)."""
        done = _run(["rev-parse", "--verify", "--quiet", f"{commit}^"], self.project)
        if done.returncode == 0:
            return done.stdout.strip()
        return _ok(["hash-object", "-t", "tree", "--stdin"], self.project, stdin="").strip()  # the empty tree's id

    def merge_base(self, base: str, ref: str) -> str:
        """Where `ref` left `base`: the commit both have, so a branch shows only its own changes (`base...ref`)."""
        return _ok(["merge-base", base, ref], self.project).strip()

    def subject(self, commit: str) -> str:
        """The first line of the commit's message: "Add parser"."""
        return _ok(["log", "-1", "--format=%s", commit], self.project).strip()

    def remote_of(self, ref: str) -> str | None:
        """ "origin/feature-x" -> "origin" when the repo has a remote by that name; else None (a local branch)."""
        first = ref.split("/", 1)[0]  # "origin"
        remotes = _ok(["remote"], self.project).split()  # ["origin", "upstream"]
        if "/" in ref and first in remotes:
            return first
        return None

    def fetch(self, remote: str) -> None:
        _ok(["fetch", "--quiet", remote], self.project)

    def changed_files(self, base: str, head: str | None) -> list[ChangedFile]:
        """What changed from `base` to `head`; `head` None = to the files on disk, new untracked files included.

        Steps:
        1. On disk: the folder as a tree now (untracked files too, ignored ones not), so git compares two trees.
        2. `git diff --name-status -z`: "M\\0src/app.py\\0", a rename "R100\\0old.py\\0new.py\\0".
        3. Read the fields in turn: a letter, then one path (two for a rename or a copy: the new one counts).
        """
        # step 1
        after = self.folder_tree(NOW_INDEX) if head is None else head
        # step 2
        output = _ok(["diff", "--name-status", "-z", "-M", "--relative", base, after], self.project)
        fields = output.split("\0")
        # step 3
        changed: list[ChangedFile] = []
        index = 0
        while index + 1 < len(fields):
            letter = fields[index][:1]  # "R100" -> "R"
            if letter in ("R", "C"):
                changed.append(ChangedFile(path=fields[index + 2], kind="changed"))
                index += 3
                continue
            changed.append(ChangedFile(path=fields[index + 1], kind=_KINDS.get(letter, "changed")))
            index += 2
        return changed

    def patch(self, base: str, head: str | None) -> str:
        """The diff itself, as `git diff` prints it, from `base` to `head` (None = the files on disk) (M29)."""
        after = self.folder_tree(NOW_INDEX) if head is None else head
        return _ok(["diff", "-M", "--relative", base, after], self.project)

    def folder_tree(self, index: str) -> str:
        """The project folder as it is now, saved as a git tree; its id: "e78d10b..." (M28).

        Steps:
        1. Use the private index `index` (".change-review/now.index"), never `.git/index`.
        2. Start from HEAD (`--reset` keeps what the index knew about unchanged files, so they are not read again,
           and never stops on a file that changed since the last time).
        3. Add the project folder as it is: new, changed and deleted files; .gitignore is followed, and our folder has
           a `*` .gitignore of its own. (Naming it in an `:(exclude)` would fail when the project ignores it too.)
        4. Save the index as a tree.
        """
        # step 1
        ignore_state(self.project)
        env = {"GIT_INDEX_FILE": str((self.project / index).resolve())}
        with _INDEX_LOCK:
            # step 2
            _ok(["read-tree", "--reset", "HEAD"], self.project, env=env)
            # step 3
            _ok(["add", "-A", "--", "."], self.project, env=env)
            # step 4
            return _ok(["write-tree"], self.project, env=env).strip()

    def id_of(self, rev: str) -> str:
        """The full id of a commit or a tree: "HEAD" -> "a1b2c3d...". Unknown -> GitFailed."""
        return _ok(["rev-parse", "--verify", "--quiet", rev], self.project).strip()

    def tree_of(self, rev: str) -> str:
        """The tree a commit holds: "78d5fc5" -> "e78d10b..."."""
        return _ok(["rev-parse", f"{rev}^{{tree}}"], self.project).strip()

    def take_photo(self, name: str) -> str:
        """Save the folder as a commit on no branch, parent HEAD, named `refs/change-review/<name>` (M28).

        Steps:
        1. The folder as a tree, with `check`'s own private index.
        2. Wrap it in a commit whose parent is HEAD; no branch moves.
        3. Name it, so git keeps it: "refs/change-review/005". A name that exists moves to the new photo.
        """
        # step 1
        tree = self.folder_tree(PHOTO_INDEX)
        # step 2
        head = self.commit_of("HEAD")
        message = f"change-review {name}"
        commit = _ok(
            ["commit-tree", tree, "-p", head, "--no-gpg-sign", "-m", message], self.project, env=_PHOTO_AUTHOR
        ).strip()
        # step 3
        _ok(["update-ref", f"{PHOTOS}{name}", commit], self.project)
        return commit

    def photos(self) -> list[Photo]:
        """Every photo, by its name: [Photo("004", ...), Photo("005", ...)]."""
        fields = "%(refname:lstrip=2)%00%(objectname)%00%(parent)"
        output = _ok(["for-each-ref", f"--format={fields}", PHOTOS], self.project)
        found: list[Photo] = []
        for line in output.splitlines():
            name, commit, parents = line.split("\0")  # "005", "78d5fc5...", "a1b2c3d..."
            parent = parents.split(" ")[0]
            found.append(Photo(name=name, commit=commit, parent=parent))
        return found

    def drop_photo(self, name: str) -> None:
        _ok(["update-ref", "-d", f"{PHOTOS}{name}"], self.project)

    def prune_worktrees(self) -> None:
        """Forget worktrees whose folder is gone (`off --all` deleted `.change-review/worktrees/`)."""
        _ok(["worktree", "prune"], self.project)

    def refs_folder(self) -> Path:
        """git's own `refs` folder, where the photos' names live: ".../.git/refs" (M28: the watcher watches it)."""
        common = _ok(["rev-parse", "--git-common-dir"], self.project).strip()  # ".git", or "/work/repo/.git"
        return (self.project / common / "refs").resolve()

    def show(self, rev: str, relative_path: str) -> bytes | None:
        """The file as commit `rev` has it; None when the commit has no such file. `./`: from the project folder."""
        done = _run_bytes(["show", f"{rev}:./{relative_path}"], self.project)
        if done.returncode != 0:
            return None
        return done.stdout

    def listed_files(self, folder: Path) -> list[str]:
        """Every file git would show in `folder` (tracked and new, not ignored), from that folder: ["src/app.py"]."""
        output = _ok(["ls-files", "--cached", "--others", "--exclude-standard", "-z"], folder)
        return _paths(output)

    def put_worktree(self, folder: Path, commit: str) -> None:
        """Check `commit` out in `folder`, a second working folder of the same repo (`git worktree`).

        There already (a run before) -> move it to the commit; else make it. No branch is made: `--detach`.
        """
        if (folder / ".git").exists():
            _ok(["checkout", "--quiet", "--force", "--detach", commit], folder)
            return
        folder.parent.mkdir(parents=True, exist_ok=True)
        _ok(["worktree", "add", "--quiet", "--detach", str(folder), commit], self.project)


def ignore_state(project: Path) -> None:
    """`.change-review/.gitignore` with `*`: our own files (the private indexes, the worktrees, the chat) are never
    part of a tree we make, nor of `git status`.

    The one rule every project gets. The project's own `.gitignore` line `.change-review/` is there only where `init`
    ran; `branch origin/x` in a coworker's repo, or `open` without `init`, has none. Written again before every tree,
    so a deleted one comes back."""
    ignore = project / STATE / ".gitignore"
    if not ignore.is_file():
        ignore.parent.mkdir(parents=True, exist_ok=True)
        ignore.write_text("*\n", encoding="utf-8")


def _paths(output: str) -> list[str]:
    paths: list[str] = []
    for path in output.split("\0"):
        if path != "":
            paths.append(path)
    return paths


def _run(
    args: list[str], folder: Path, stdin: str | None = None, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run git in `folder`. `env` adds to the environment: {"GIT_INDEX_FILE": ".../now.index"}."""
    full_env = None if env is None else {**os.environ, **env}
    try:
        return subprocess.run(
            ["git", *args],
            cwd=folder,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
            env=full_env,
        )
    except FileNotFoundError as error:
        raise GitFailed("git is not installed, or not on PATH.") from error


def _run_bytes(args: list[str], folder: Path) -> subprocess.CompletedProcess[bytes]:
    """Like `_run`, but the output stays bytes: a file may not be text."""
    try:
        return subprocess.run(["git", *args], cwd=folder, capture_output=True, timeout=120, check=False)
    except FileNotFoundError as error:
        raise GitFailed("git is not installed, or not on PATH.") from error


def _ok(args: list[str], folder: Path, stdin: str | None = None, env: dict[str, str] | None = None) -> str:
    """Run git and give its output; a failure -> GitFailed with git's own message."""
    done = _run(args, folder, stdin, env)
    if done.returncode != 0:
        message = done.stderr.strip() or f"exit {done.returncode}"
        raise GitFailed(f"git {args[0]} failed: {message}")
    return done.stdout
