"""`change-review init`: set a project up in one command (piece 6 step 1).

Safe to run again: it never overwrites change-review.toml, and in AGENTS.md it only replaces its own block.
"""

import json
import re
from pathlib import Path

from change_review.actions.templates import read_template
from change_review.actions.test_setups import detect_in
from change_review.core.test_command import JUSTFILE_NAMES, FoundCommand
from change_review.settings import FILE_NAME, Settings

START = "<!-- change-review:start -->"
END = "<!-- change-review:end -->"
SKILL = ".claude/skills/change-review/SKILL.md"
RULES_FILE = "CHANGE_REVIEW.md"  # the long rules (questions, line notes); AGENTS.md's block points to it
IGNORE = ".change-review/"  # the chat history lives there (M8)
# Agents that don't read AGENTS.md on their own, but import a file named on a line `@AGENTS.md` (M22).
POINTER_FILES = ["CLAUDE.md", "GEMINI.md"]
IMPORT_LINE = "@AGENTS.md"
# The shortcut init adds to a justfile the project has (M35). Never a `test` recipe: M33 would pick `just test` then.
RECIPE = (
    "# Open the change-review page of your uncommitted work; `just review --base main` compares with main\n"
    "review *args:\n"
    "    change-review open {{args}}\n"
)
_REVIEW_RECIPE = re.compile(r"(?m)^@?review(\s[^:\n]*)?:(?!=)")  # "review:" or "review *args:", not "review := 1"


def init_project(project: Path) -> list[str]:
    """Returns one line per thing done: ["wrote change-review.toml", ...].

    Steps:
    1. change-review.toml with every default, commented out, but the test command its files show (M20); an existing
       one is kept.
    2. The notes folder, where the agent writes its review files.
    3. AGENTS.md: put in, or replace, the short block between the two markers; CHANGE_REVIEW.md: the long rules,
       written again each time (the block points to it).
    4. The Claude Code skill: both, in one file.
    5. .gitignore gets `.change-review/`.
    6. CLAUDE.md and GEMINI.md import AGENTS.md (M22): made, or the line added once; your own text stays.
    7. A justfile at the root gets the `review` recipe (M35); no justfile -> none is made.
    """
    done: list[str] = []
    settings = Settings()
    # step 1
    toml = project / FILE_NAME
    if toml.exists():
        done.append(f"kept {FILE_NAME}")
    else:
        found = _find_test_command(project)
        toml.write_text(_commented_defaults(settings, found), encoding="utf-8")
        done.append(f"wrote {FILE_NAME}")
        if found is not None:
            done.append(f"test_command: {' '.join(found.command)} (found {found.because})")
    # step 2
    (project / settings.notes_dir).mkdir(parents=True, exist_ok=True)
    done.append(f"made {settings.notes_dir}/")
    # step 3
    rules = read_template("agents_block.md")
    agents = project / "AGENTS.md"
    old = agents.read_text(encoding="utf-8") if agents.exists() else ""
    agents.write_text(with_block(old, rules), encoding="utf-8")
    done.append("updated the change-review block in AGENTS.md")
    details = read_template("change_review_rules.md")
    (project / RULES_FILE).write_text(details, encoding="utf-8")
    done.append(f"wrote {RULES_FILE}")
    # step 4
    skill = project / SKILL
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text(read_template("skill.md").replace("{rules}", f"{rules}\n{details}"), encoding="utf-8")
    done.append(f"wrote {SKILL}")
    # step 5
    if _add_ignore(project / ".gitignore"):
        done.append(f"added {IGNORE} to .gitignore")
    # step 6
    for name in POINTER_FILES:
        if _add_import(project / name):
            done.append(f"{name} imports AGENTS.md")
    # step 7
    justfile = find_justfile(project)
    if justfile is not None:
        if _add_recipe(justfile):
            done.append(f"added the review recipe to {justfile.name}")
        else:
            done.append(f"kept the review recipe in {justfile.name}")
    return done


def find_justfile(project: Path) -> Path | None:
    """The project's root justfile, by its real name: on macOS `Justfile` also opens as `justfile`."""
    names = {path.name for path in project.iterdir()}
    for name in JUSTFILE_NAMES:
        if name in names and (project / name).is_file():
            return project / name
    return None


def _add_recipe(justfile: Path) -> bool:
    """Add RECIPE at the end; False when the file has a `review` recipe already (yours or ours)."""
    text = justfile.read_text(encoding="utf-8")
    if _REVIEW_RECIPE.search(text):
        return False
    if text and not text.endswith("\n"):
        text += "\n"
    gap = "\n" if text else ""  # "test:\n    pytest\n" -> "test:\n    pytest\n\n# Open ...\nreview *args:\n..."
    justfile.write_text(f"{text}{gap}{RECIPE}", encoding="utf-8")
    return True


def with_block(text: str, rules: str) -> str:
    """`text` with the block between the markers set to `rules`; added at the end when there is no block yet."""
    block = f"{START}\n{rules.rstrip()}\n{END}\n"
    start = text.find(START)
    end = text.find(END)
    if start != -1 and end > start:
        after = text[end + len(END) :].removeprefix("\n")
        return text[:start] + block + after
    if text and not text.endswith("\n"):
        text += "\n"
    gap = "\n" if text else ""
    return text + gap + block


def without_block(text: str) -> str:
    """`text` without the block between the markers (`change-review off`, M24); the same text when it has none."""
    start = text.find(START)
    end = text.find(END)
    if start == -1 or end < start:
        return text
    before = text[:start]
    after = text[end + len(END) :].removeprefix("\n")
    if after == "" and before.strip() != "":
        before = before.rstrip("\n") + "\n"  # the blank line `with_block` put before the block goes too
    return before + after


def _find_test_command(project: Path) -> FoundCommand | None:
    """What the files at the project's root say about its tests: pom.xml -> ./mvnw test (core/test_command.py)."""
    return detect_in(project)


def _commented_defaults(settings: Settings, found: FoundCommand | None) -> str:
    """Every setting as a commented TOML line: `# test_command = ["just", "test"]`. JSON values are valid TOML here.

    The test command the project's files show is a real line: `test_command = ["./mvnw", "test"]  # found pom.xml`.
    """
    lines = ["# change-review settings. Each line with # is the default; remove the # to change one.", ""]
    for key, value in settings.model_dump(exclude={"chat"}).items():
        if key == "test_command":
            lines.append(_test_command_line(found))
            continue
        if value is None:
            continue
        lines.append(f"# {key} = {json.dumps(value)}")
    lines.extend(["", "# [chat]"])
    for key, value in settings.chat.model_dump(exclude_none=True).items():
        lines.append(f"# {key} = {json.dumps(value)}")
    return "\n".join(lines) + "\n"


def _test_command_line(found: FoundCommand | None) -> str:
    """Found -> a real line: `test_command = ["./mvnw", "test"]  # found pom.xml`. Not found -> an example, commented:
    Run tests finds the command when it runs (M33)."""
    if found is not None:
        return f"test_command = {json.dumps(found.command)}  # found {found.because}"
    return '# test_command = ["just", "test"]  # not set: Run tests finds it from the project\'s files'


def _add_ignore(gitignore: Path) -> bool:
    lines = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
    if IGNORE in lines:
        return False
    lines.append(IGNORE)
    gitignore.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def _add_import(path: Path) -> bool:
    """Add the line `@AGENTS.md` to the file, after your text; False when it has the line already."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if IMPORT_LINE in text.splitlines():
        return False
    if text and not text.endswith("\n"):
        text += "\n"
    gap = "\n" if text else ""  # "# My rules\n" -> "# My rules\n\n@AGENTS.md\n"
    path.write_text(f"{text}{gap}{IMPORT_LINE}\n", encoding="utf-8")
    return True
