"""`change-review off`: undo `init` (M24). Removes only what `init` marked as its own, so your text stays.

Level 1: the agent rules go, so agents stop writing review files; your data stays and `init` turns it back on.
`--all` also deletes the settings, `.change-review/` and the photos (M28). The notes folder is never deleted: it holds
the review files.
"""

import shutil
from pathlib import Path

from change_review.actions.init_project import (
    IGNORE,
    IMPORT_LINE,
    POINTER_FILES,
    RECIPE,
    RULES_FILE,
    SKILL,
    find_justfile,
    without_block,
)
from change_review.actions.photos import drop_all_photos
from change_review.settings import FILE_NAME, load_settings

STATE = IGNORE.rstrip("/")  # ".change-review"


def turn_off(project: Path, everything: bool) -> list[str]:
    """Returns one line per thing removed; ["change-review is already off here: nothing to remove."] when none.

    Steps:
    1. AGENTS.md: take the block out; a file that held only the block is deleted.
    2. CHANGE_REVIEW.md and the Claude Code skill: deleted (init writes them whole).
    3. CLAUDE.md and GEMINI.md: the `@AGENTS.md` line out; a file that held only that line is deleted.
    4. The justfile: the `review` recipe init added goes (M35); one you changed stays.
    5. `everything`: change-review.toml, `.change-review/` and its .gitignore line go too, and the photos (M28). The
       notes folder stays.
    """
    done: list[str] = []
    # step 1
    agents = project / "AGENTS.md"
    if agents.is_file():
        text = agents.read_text(encoding="utf-8")
        rest = without_block(text)
        if rest != text:
            _write_or_delete(agents, rest)
            done.append("removed the change-review block from AGENTS.md")
    # step 2
    for owned in [RULES_FILE, SKILL]:
        if (project / owned).is_file():
            (project / owned).unlink()
            done.append(f"deleted {owned}")
    _remove_empty_folders(project / SKILL, project)
    # step 3
    for name in POINTER_FILES:
        if _drop_import(project / name):
            done.append(f"removed {IMPORT_LINE} from {name}")
    # step 4
    justfile = find_justfile(project)
    if justfile is not None and _drop_recipe(justfile):
        done.append(f"removed the review recipe from {justfile.name}")
    # step 5
    if everything:
        done.extend(_delete_data(project))
    if not done:
        return ["change-review is already off here: nothing to remove."]
    return done


def _write_or_delete(path: Path, text: str) -> None:
    """Write what is left; nothing but blank lines left -> the file goes."""
    if text.strip() == "":
        path.unlink()
        return
    path.write_text(text, encoding="utf-8")


def _drop_recipe(justfile: Path) -> bool:
    """Take out RECIPE as init wrote it, with the blank line before it; False when it is not there word for word."""
    text = justfile.read_text(encoding="utf-8")
    for block in ("\n" + RECIPE, RECIPE):
        if block in text:
            justfile.write_text(text.replace(block, "", 1), encoding="utf-8")  # an empty justfile stays: it is yours
            return True
    return False


def _drop_import(path: Path) -> bool:
    """Take the line `@AGENTS.md` (and the blank line init put before it) out of the file."""
    if not path.is_file():
        return False
    lines = path.read_text(encoding="utf-8").splitlines()
    if IMPORT_LINE not in lines:
        return False
    kept: list[str] = []
    for line in lines:
        if line != IMPORT_LINE:
            kept.append(line)
    while kept and kept[-1].strip() == "":
        kept.pop()  # "# Mine\n\n@AGENTS.md\n" -> "# Mine\n"
    _write_or_delete(path, "\n".join(kept) + "\n" if kept else "")
    return True


def _remove_empty_folders(file: Path, project: Path) -> None:
    """.claude/skills/change-review, then .claude/skills, then .claude: each goes only when it is empty now."""
    for folder in file.parents:
        if folder == project or not folder.is_relative_to(project):
            return
        if not folder.is_dir() or next(folder.iterdir(), None) is not None:
            return
        folder.rmdir()


def _delete_data(project: Path) -> list[str]:
    done: list[str] = []
    notes_dir = load_settings(project).notes_dir  # "docs/project-files/changes", read before the toml goes
    toml = project / FILE_NAME
    if toml.is_file():
        toml.unlink()
        done.append(f"deleted {FILE_NAME}")
    state = project / STATE
    if state.is_dir():
        shutil.rmtree(state)
        done.append(f"deleted {IGNORE}")
    gitignore = project / ".gitignore"
    if gitignore.is_file():
        lines = gitignore.read_text(encoding="utf-8").splitlines()
        if IGNORE in lines:
            lines.remove(IGNORE)
            _write_or_delete(gitignore, "\n".join(lines) + "\n" if lines else "")
            done.append(f"removed {IGNORE} from .gitignore")
    done.extend(drop_all_photos(project))
    if (project / notes_dir).is_dir():
        done.append(f"kept {notes_dir}/: it holds the review files, delete it yourself if you don't need them")
    return done
