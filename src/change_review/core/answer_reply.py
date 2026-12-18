"""What the page gets back for one answer, picked or put in order (M18).

`AnswerView` is what the API sends and what `adapters/answer_store.py` keeps per question.
"""

from pydantic import BaseModel


class AnswerView(BaseModel):
    text: str  # the picked choices' texts: "path.stem; path.name", or the steps in your order: "a → b → c"
    picked: list[int] = []  # [0, 2]: the choices you picked; empty for a workflow question
    order: list[int] = []  # [2, 0, 1]: for a workflow question, the shown steps by place, in the order you put them
    right: bool
    why: str
    answer: str | None  # the expected answer, only when wrong
    correct: list[int] = []  # [0, 1]: the right choices, sent only after you answer, to color each choice
    lines: list[int]  # [11, 14]: first and last line the question points at
    at: str  # "2026-12-09T14:05:40": local time
    takeaway: str | None = None  # "So: the tray menu calls show_settings" (M31); from the question as it is now
