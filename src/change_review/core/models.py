"""The shape of a review.json, checked once when the file is loaded (PLAN 6.1).

Used by adapters/review_store.py to load and save, and later by the actions and the API. Unknown fields the AI wrote
are kept (`extra="allow"`), so saving never loses them. `last_run` and `done` are written by the page, not the AI (M9).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from change_review.core.run_summary import RunResult

Status = Literal["open", "accepted", "typed", "rejected"]  # "typed" is for steps only (core/status.py checks it)


class Edit(BaseModel):
    model_config = ConfigDict(extra="allow")

    by: Literal["chat"]  # who changed the file in project-files
    what: str  # "use a small parser, not a regex"


class Step(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str  # "base"
    file: str  # "src/app/base.py", relative to the project
    kind: Literal["new", "changed"]
    title: str  # "TestCase and Adapter"
    purpose: str
    how: str
    status: Status = "open"
    edits: list[Edit] = []
    reason: str | None = None  # set by Reject: "too big"


class TestEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str  # "test_detect_maven_project"
    file: str  # "tests/test_maven.py"
    checks: str  # "pom.xml means Maven"
    status: Status = "open"
    reason: str | None = None


class DoneSignal(BaseModel):
    """You clicked Done: the report it sent. Kept in the file so a restart still shows it (M9)."""

    report: str  # "change 004: 1 accepted, ...\nwaiting for your prompt"
    at: str  # "2026-12-08T14:05:40": local time


class Review(BaseModel):
    model_config = ConfigDict(extra="allow")

    change: str  # "004"
    title: str  # "Find a Maven project's tests"
    version: int = 1  # the shape version of review.json, not the file version of the store
    steps: list[Step]
    tests: list[TestEntry]
    last_run: RunResult | None = None  # the last test run from the page; the AI leaves it alone (M9)
    done: DoneSignal | None = None  # set by Done, cleared by Reopen and `open --wait`; the AI leaves it alone (M9)


def review_schema() -> dict[str, object]:
    """The JSON Schema of a review.json, made from the models so it never drifts (`change-review schema`)."""
    return Review.model_json_schema()
