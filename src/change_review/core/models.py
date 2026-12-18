"""The shape of a review.json, checked once when the file is loaded (PLAN 6.1, M27).

The agent writes one per change, next to its code: a title, the questions of the Diagram tab and the notes beside the
lines (M18). Since M27 nothing else: the changed files come from git. Unknown fields are allowed, so a review.json from
before M27 (with `steps`, `tests`, `done`, `last_run`) still loads; the page ignores those fields.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# "goal" (M31): what can you do now that you couldn't before; the first question of each feature's part
QuestionKind = Literal["goal", "trace", "why", "what_if", "test", "language", "system_design"]


class Question(BaseModel):
    """One question of the Diagram tab (M18). Line numbers are lines of the file after the change."""

    model_config = ConfigDict(extra="allow")

    kind: QuestionKind
    file: str  # "src/app/maven.py", relative to the project
    lines: tuple[int, int]  # (11, 14): first and last line that hold the answer
    question: str  # "A folder has BTest.java and ATest.java. What does list_tests(folder) return?"
    answer: str  # the expected answer; the page shows it only after a wrong one
    common_mistake: str  # "the order rglob finds them in; line 14 sorts": the page shows it after a wrong answer
    # A question has `choices` or `workflow`, never both and never neither (`change-review check`).
    choices: list[str] = []  # ["path.stem", "path.name"]: the page shows them to pick from
    correct: list[int] = []  # [0]: the right choices, by place in `choices`, from 0
    pick: Literal["one", "many"] = "one"  # one: radio buttons, exactly one right; many: checkboxes
    workflow: list[str] = []  # ["Start with an empty list", ...]: steps in the right order; the page shuffles them
    # M31: the page shows one part per feature, in the order the features first come. None: an old review file.
    feature: str | None = None  # "Tray menu opens Settings"
    takeaway: str | None = None  # "So: the tray menu calls show_settings": shown once you answered


class LineNote(BaseModel):
    """A note beside one line of code in the file view, "Explain lines" (M18)."""

    model_config = ConfigDict(extra="allow")

    file: str  # "src/app/maven.py"
    line: int  # 13: a line of the file after the change
    note: str  # "**.stem** is the file name without its last suffix"


class Review(BaseModel):
    model_config = ConfigDict(extra="allow")

    change: str  # "004"
    title: str  # "Find a Maven project's tests"
    version: int = 1  # the shape version of review.json, not the file version of the store
    questions: list[Question] = []  # the Diagram tab's questions (M18); at most 8 per feature (M31)
    line_notes: list[LineNote] = []  # notes beside the code in the file view (M18)


def review_schema() -> dict[str, object]:
    """The JSON Schema of a review.json, made from the models so it never drifts (`change-review schema`)."""
    return Review.model_json_schema()
