"""`change-review init`: set a project up in one command (piece 6 step 1).

Safe to run again: it never overwrites change-review.toml, and in AGENTS.md it only replaces its own block.
"""

import json
from pathlib import Path

from change_review.actions.templates import read_template
from change_review.settings import FILE_NAME, Settings

START = "<!-- change-review:start -->"
END = "<!-- change-review:end -->"
SKILL = ".claude/skills/change-review/SKILL.md"
IGNORE = ".change-review/"  # the chat history lives there (M8)


def init_project(project: Path) -> list[str]:
    """Returns one line per thing done: ["wrote change-review.toml", ...].

    Steps:
    1. change-review.toml with every default, commented out; an existing one is kept.
    2. The project-files folder and the notes folder.
    3. AGENTS.md: put in, or replace, the block between the two markers.
    4. The Claude Code skill (same rules as the block).
    5. .gitignore gets `.change-review/`.
    """
    done: list[str] = []
    settings = Settings()
    # step 1
    toml = project / FILE_NAME
    if toml.exists():
        done.append(f"kept {FILE_NAME}")
    else:
        toml.write_text(_commented_defaults(settings), encoding="utf-8")
        done.append(f"wrote {FILE_NAME}")
    # step 2
    for folder in [settings.ai_dir, settings.notes_dir]:
        (project / folder).mkdir(parents=True, exist_ok=True)
    done.append(f"made {settings.ai_dir}/ and {settings.notes_dir}/")
    # step 3
    rules = read_template("agents_block.md")
    agents = project / "AGENTS.md"
    old = agents.read_text(encoding="utf-8") if agents.exists() else ""
    agents.write_text(with_block(old, rules), encoding="utf-8")
    done.append("updated the change-review block in AGENTS.md")
    # step 4
    skill = project / SKILL
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text(read_template("skill.md").replace("{rules}", rules), encoding="utf-8")
    done.append(f"wrote {SKILL}")
    # step 5
    if _add_ignore(project / ".gitignore"):
        done.append(f"added {IGNORE} to .gitignore")
    return done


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


def _commented_defaults(settings: Settings) -> str:
    """Every setting as a commented TOML line: `# test_command = ["just", "test"]`. JSON values are valid TOML here."""
    lines = ["# change-review settings. Every line is the default; remove the # to change one.", ""]
    for key, value in settings.model_dump(exclude={"chat"}).items():
        lines.append(f"# {key} = {json.dumps(value)}")
    lines.extend(["", "# [chat]"])
    for key, value in settings.chat.model_dump(exclude_none=True).items():
        lines.append(f"# {key} = {json.dumps(value)}")
    return "\n".join(lines) + "\n"


def _add_ignore(gitignore: Path) -> bool:
    lines = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
    if IGNORE in lines:
        return False
    lines.append(IGNORE)
    gitignore.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True
