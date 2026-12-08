"""with_block: add the AGENTS.md block, replace it, and keep the text around it."""

import pytest

from change_review.actions.init_project import END, START, with_block

pytestmark = pytest.mark.ai_generated


def test_empty_file_gets_only_the_block() -> None:
    assert with_block("", "rules") == f"{START}\nrules\n{END}\n"


def test_block_goes_after_a_blank_line() -> None:
    assert with_block("# Agents", "rules") == f"# Agents\n\n{START}\nrules\n{END}\n"


def test_block_is_replaced_in_place() -> None:
    text = f"top\n{START}\nold\n{END}\nbottom\n"

    assert with_block(text, "new") == f"top\n{START}\nnew\n{END}\nbottom\n"


def test_twice_is_the_same_as_once() -> None:
    once = with_block("top\n", "rules")

    assert with_block(once, "rules") == once
