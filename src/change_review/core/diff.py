"""One file as rows for the page's file view (M12): the whole file as a diff, or the whole file as it is.

Pure: it gets two texts and gives rows. `actions/files.py` reads the files and calls it.
"""

import difflib
from typing import Literal

from pydantic import BaseModel

Sign = Literal[" ", "+", "-"]  # same line, added by the AI's copy, removed from the project's file


class DiffLine(BaseModel):
    sign: Sign
    old: int | None  # 12: the line number in the project's file; None for a "+" line
    new: int | None  # 14: the line number in the AI's copy; None for a "-" line
    text: str  # the line without its newline


def full_diff(old_text: str, new_text: str) -> list[DiffLine]:
    """Every line of both files, in order: unchanged lines once, then removed before added where they differ.

    Steps:
    1. Split both texts into lines and let difflib match them (no "junk" guessing: a blank line is a line).
    2. Walk difflib's opcodes: equal -> " " rows; delete -> "-"; insert -> "+"; replace -> the "-" rows, then the "+".
    """
    # step 1
    old_lines = old_text.splitlines()  # ["ADAPTERS = []"]
    new_lines = new_text.splitlines()
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    # step 2
    rows: list[DiffLine] = []
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(old_end - old_start):
                rows.append(_same(old_lines, old_start + offset, new_start + offset))
            continue
        for index in range(old_start, old_end):  # "delete" and the first half of "replace"
            rows.append(DiffLine(sign="-", old=index + 1, new=None, text=old_lines[index]))
        for index in range(new_start, new_end):  # "insert" and the second half of "replace"
            rows.append(DiffLine(sign="+", old=None, new=index + 1, text=new_lines[index]))
    return rows


def whole_file(text: str) -> list[DiffLine]:
    """A file that is not in the change: every line as it is, numbered on the "new" side."""
    rows: list[DiffLine] = []
    for index, line in enumerate(text.splitlines()):
        rows.append(DiffLine(sign=" ", old=None, new=index + 1, text=line))
    return rows


def _same(old_lines: list[str], old_index: int, new_index: int) -> DiffLine:
    return DiffLine(sign=" ", old=old_index + 1, new=new_index + 1, text=old_lines[old_index])
