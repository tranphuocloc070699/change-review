"""The shape of a review.json, checked once when the file is loaded (PLAN 6.1, M27).

The agent writes one per change, next to its code: a title, the questions (M18), the notes beside the lines (M18) and
the flow diagrams of the Diagram tab (M38). Since M27 nothing else: the changed files come from git. Unknown fields
are allowed, so a review.json from before M27 (with `steps`, `tests`, `done`, `last_run`) still loads; the page
ignores those fields.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


FlowKind = Literal["start", "step", "decision", "end"]  # a pill, a box, a yes/no diamond, a pill
Change = Literal["new", "changed", "same"]  # same: the piece was there before; the flow shows how the change meets it


class FlowBox(BaseModel):
    """One box of a flow diagram on the Diagram tab (M38). Boxes are numbered by their place, from 1."""

    model_config = ConfigDict(extra="allow")

    id: str  # "pom": what arrows name
    kind: FlowKind
    text: str  # "Is there a pom.xml?": at most 60 characters
    why: str  # "detect() asks only for pom.xml: every Maven project has one; a src/test/java folder may be missing"
    file: str | None = None  # "src/app/maven.py": where its code is; None for a box outside the code ("User clicks")
    lines: list[int] | None = None  # [7, 8]: first and last (`check` wants two); a list, so the page's type is plain
    change: Change = "same"
    purpose: str | None = None  # "plugs Maven in": what a new or changed box is for, shown under its text (M39)


class FlowArrow(BaseModel):
    """`from` leads to `to`. In JSON the first field is `from` (a Python keyword, so `from_` here)."""

    model_config = ConfigDict(extra="allow", serialize_by_alias=True, validate_by_name=True)

    from_: str = Field(alias="from")  # "pom"
    to: str  # "walk"
    label: str | None = None  # "yes": the answer a decision's arrow stands for, or what goes along it


class Flow(BaseModel):
    """How one feature runs, top to bottom (M38): the agent that wrote the change draws it."""

    model_config = ConfigDict(extra="allow")

    feature: str | None = None  # "Find Maven tests": the same name as the questions' part (M31)
    before: str | None = None  # "A Maven project showed no tests": what was wrong or missing before the change (M39)
    after: str | None = None  # "The app lists its *Test.java classes": what the change makes happen now (M39)
    boxes: list[FlowBox] = []
    arrows: list[FlowArrow] = []


class Review(BaseModel):
    model_config = ConfigDict(extra="allow")

    change: str  # "004"
    title: str  # "Find a Maven project's tests"
    version: int = 1  # the shape version of review.json, not the file version of the store
    questions: list[Question] = []  # the Diagram tab's questions (M18); at most 8 per feature (M31)
    line_notes: list[LineNote] = []  # notes beside the code in the file view (M18)
    flows: list[Flow] = []  # the Diagram tab's flow diagrams, one per feature (M38)


def review_schema() -> dict[str, object]:
    """The JSON Schema of a review.json, made from the models so it never drifts (`change-review schema`)."""
    return Review.model_json_schema()
