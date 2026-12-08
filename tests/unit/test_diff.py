"""core/diff.py: rows for the file view."""

import pytest

from change_review.core.diff import full_diff, whole_file

pytestmark = pytest.mark.ai_generated


def test_full_diff_replace_puts_removed_first() -> None:
    old = "a\nb\nc\n"
    new = "a\nB\nc\nd\n"

    rows = full_diff(old, new)

    signs = [(row.sign, row.old, row.new, row.text) for row in rows]
    assert signs == [
        (" ", 1, 1, "a"),
        ("-", 2, None, "b"),
        ("+", None, 2, "B"),
        (" ", 3, 3, "c"),
        ("+", None, 4, "d"),
    ]


def test_full_diff_new_file_is_all_added() -> None:
    rows = full_diff("", "x\ny\n")

    assert [row.sign for row in rows] == ["+", "+"]


def test_full_diff_same_text_has_no_changes() -> None:
    rows = full_diff("x\n\ny\n", "x\n\ny\n")

    assert {row.sign for row in rows} == {" "}
    assert len(rows) == 3


def test_whole_file_numbers_lines() -> None:
    rows = whole_file("one\ntwo")

    assert [(row.sign, row.new, row.text) for row in rows] == [(" ", 1, "one"), (" ", 2, "two")]
