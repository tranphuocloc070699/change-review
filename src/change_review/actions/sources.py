"""The three things a review page can show (M27): your uncommitted work, one commit, a branch.

Each makes a `ReviewContext` and checks that git sees a changed file, so a wrong ref or a clean folder stops the CLI
before a server starts. A commit and a branch are checked out in a worktree under `.change-review/worktrees/`, so the
files panel, the flows and Run tests read real files of that commit, and your own folder is never touched.
"""

from dataclasses import dataclass
from pathlib import Path

from change_review.actions.photos import drop_old_photos
from change_review.actions.review_context import ReviewContext, load_change
from change_review.adapters.git_repo import GitRepo, ignore_state
from change_review.core.errors import NoChanges
from change_review.core.source import DiffSource, slug
from change_review.settings import load_settings

STATE = ".change-review"  # kept out of git by its own `*` .gitignore (`GitRepo.ignore_state`)


@dataclass(frozen=True)
class Session:
    context: ReviewContext  # serve this
    lines: list[str]  # what the command prints first: ["worktree: .change-review/worktrees/commit-3f2a9c4"]


def open_work(project: Path, base: str = "HEAD") -> Session:
    """`change-review open [--base main]`: what changed on disk since `base`, untracked files included."""
    git = GitRepo(project)
    git.prefix()  # not a repo -> NotAGitRepo, before anything else
    git.commit_of(base)  # an unknown base -> RefNotFound
    drop_old_photos(git)  # photos from before your last commit explain nothing on disk (M28)
    source = DiffSource(
        kind="work",
        base=base,
        head=None,
        label=f"Uncommitted changes since {base}",
        name="work" if base == "HEAD" else f"work-{slug(base)}",
    )
    return _session(project, source, after=project, git=git, lines=[])


def open_commit(project: Path, ref: str) -> Session:
    """`change-review commit 3f2a9c4`: what one commit changed, against its parent.

    Steps:
    1. Ask git: is this a repo, which commit the ref is, its parent and its subject.
    2. Check the commit out in a worktree, then serve it.
    """
    # step 1
    git = GitRepo(project)
    prefix = git.prefix()  # "" or "pkg/"
    commit = git.commit_of(ref)
    short = commit[:7]  # "3f2a9c4"
    source = DiffSource(
        kind="commit",
        base=git.parent_of(commit),
        head=commit,
        label=f"Commit {short}: {git.subject(commit)}",
        name=f"commit-{short}",
    )
    # step 2
    worktree = _worktree(project, git, source.name, commit)
    return _session(project, source, after=project / worktree / prefix, git=git, lines=[f"worktree: {worktree}"])


def open_branch(project: Path, ref: str, base: str = "HEAD", fetch: bool = True) -> Session:
    """`change-review branch origin/feature-x`: what a branch changed since it left `base` (M21), before you pull it.

    Steps:
    1. Ask git: is this a repo, fetch the ref's remote ("origin/x" -> origin), which commit the ref is.
    2. Their changes since they left `base`: the merge-base is the before side.
    3. Check their commit out in a worktree, then serve it.
    """
    # step 1
    git = GitRepo(project)
    prefix = git.prefix()
    remote = git.remote_of(ref)
    if fetch and remote is not None:
        git.fetch(remote)
    commit = git.commit_of(ref)
    # step 2
    name = f"branch-{slug(ref)}"  # "branch-origin-feature-x"
    source = DiffSource(
        kind="branch",
        base=git.merge_base(base, commit),
        head=commit,
        label=f"Branch {ref}",
        name=name,
    )
    # step 3
    worktree = _worktree(project, git, name, commit)
    return _session(project, source, after=project / worktree / prefix, git=git, lines=[f"worktree: {worktree}"])


def _session(project: Path, source: DiffSource, after: Path, git: GitRepo, lines: list[str]) -> Session:
    """The context, once the change is known to have a file to show; none -> NoChanges. Also makes sure the session's
    own state (answers, chat, worktrees) never shows up as a change itself."""
    ignore_state(project)
    context = ReviewContext(project=project, settings=load_settings(project), source=source, after=after, git=git)
    if not load_change(context).files:
        what = f"since {source.base}" if source.kind == "work" else f"in {source.label}"  # "in Branch origin/x"
        raise NoChanges(f"Nothing changed {what}.")
    return Session(context=context, lines=lines)


def _worktree(project: Path, git: GitRepo, name: str, commit: str) -> str:
    """Put `commit` in `.change-review/worktrees/<name>`."""
    ignore_state(project)
    worktree = f"{STATE}/worktrees/{name}"  # ".change-review/worktrees/commit-3f2a9c4"
    git.put_worktree(project / worktree, commit)
    return worktree
