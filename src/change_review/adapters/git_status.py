"""What git knows about the project: the changed files, for `check`'s "changed outside the review" warning (piece 6
step 2), and every file it would show, for the files panel (M12)."""

import subprocess
from pathlib import Path


class GitPorcelain:
    """The real `GitStatus`: `git status --porcelain`, the format made for scripts (stable across git versions)."""

    def changed_files(self, folder: Path) -> list[str] | None:
        """Steps:
        1. Run git; no git, or not a repo -> None.
        2. Each line is "XY path" or "R  old -> new": keep the path (the new one for a rename).
        """
        # step 1
        output = _git(["status", "--porcelain", "--untracked-files=all"], folder)
        if output is None:
            return None
        # step 2
        paths: list[str] = []
        for line in output.splitlines():
            path = line[3:]  # " M tests/test_existing.py" -> "tests/test_existing.py"
            if " -> " in path:
                path = path.split(" -> ", 1)[1]
            paths.append(path.strip('"'))
        return paths

    def listed_files(self, folder: Path) -> list[str] | None:
        """`git ls-files`: tracked (--cached) and new (--others) files, minus what .gitignore names. -z: no quoting."""
        output = _git(["ls-files", "--cached", "--others", "--exclude-standard", "-z"], folder)
        if output is None:
            return None
        paths: list[str] = []
        for path in output.split("\0"):
            if path != "":
                paths.append(path)
        return paths

    def committed_text(self, folder: Path, relative_path: str) -> bytes | None:
        """`./` makes the path relative to `folder`, so a project inside a bigger repo works too."""
        try:
            done = subprocess.run(
                ["git", "show", f"HEAD:./{relative_path}"],
                cwd=folder,
                capture_output=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError:
            return None
        if done.returncode != 0:
            return None
        return done.stdout


def _git(args: list[str], folder: Path) -> str | None:
    """Run git in `folder` and give its output; None when there is no git or the folder is not a repo."""
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except FileNotFoundError:
        return None
    if done.returncode != 0:
        return None
    return done.stdout
