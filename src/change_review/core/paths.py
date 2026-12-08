"""Is a path from review.json or from the page safe to use? One place for that question (CONVENTIONS, DRY table).

Pure: it looks only at the text of the path, never at the disk.
"""

from pathlib import PurePosixPath


def is_inside(relative_path: str) -> bool:
    """True when the path stays inside the project folder.

    Steps:
    1. Refuse an absolute path ("/etc/hosts").
    2. Walk the parts and count how deep we are; ".." goes one up. Going above the project is refused.
    """
    # step 1
    path = PurePosixPath(relative_path)  # "src/app/../app/base.py"
    if path.is_absolute():
        return False
    # step 2
    depth = 0
    for part in path.parts:  # "src", "app", "..", "app", "base.py"
        if part == "..":
            depth -= 1
        else:
            depth += 1
        if depth < 0:
            return False
    return True


def is_in_git_folder(relative_path: str) -> bool:
    """True when the path is git's own folder or a file in it: ".git/config", "vendor/lib/.git/hooks/pre-commit".

    Any case counts (".GIT/config"): the disk of a Mac or of Windows ignores case, so it is the same file there.
    git runs what its config and hooks say, so nothing may read or write there: the store refuses such a path in a
    review.json, and the files panel never shows one.
    """
    for part in PurePosixPath(relative_path).parts:  # ".GIT", "config"
        if part.lower() == ".git":
            return True
    return False
