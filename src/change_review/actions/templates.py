"""The text files that ship inside the package (`src/change_review/templates/`): the AGENTS.md block, the skill, the
chat prompt."""

from importlib import resources


def read_template(name: str) -> str:
    """ "agents_block.md" -> its text."""
    return resources.files("change_review").joinpath("templates", name).read_text(encoding="utf-8")
