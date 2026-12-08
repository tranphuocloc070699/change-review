"""`change-review check 004`: the agent checks its own work before it says a change is ready (piece 6 step 2).

Errors (exit 1) are things the page can't show; warnings (exit 0) are the two safety nets: a file the AI wrote but no
review lists, and a project file changed outside any review.
"""

from dataclasses import dataclass, field
from pathlib import Path

from change_review.actions.review_context import open_review
from change_review.adapters.git_status import GitPorcelain
from change_review.adapters.review_store import ReviewStore
from change_review.core.errors import AppError
from change_review.core.models import Review
from change_review.core.ports import GitStatus
from change_review.core.test_source import find_test_function


@dataclass
class CheckResult:
    errors: list[str] = field(default_factory=list)  # ["step 'base': no file at docs/project-files/src/app/base.py"]
    warnings: list[str] = field(default_factory=list)  # ["not listed in any review: src/app/extra.py"]
    ok: str | None = None  # "OK, 3 steps, 3 tests" when there is no error

    def lines(self) -> list[str]:
        lines = list(self.errors)
        for warning in self.warnings:
            lines.append(f"warning: {warning}")
        if self.ok is not None:
            lines.append(self.ok)
        return lines


def check_change(project: Path, number: str, git: GitStatus | None = None) -> CheckResult:
    """Steps:
    1. Load the review: bad JSON or shape -> one error, and stop (nothing else can be checked).
    2. Each step's file must be in project-files; each test function must be in its test file there.
    3. Warn about files in project-files that no review lists and that differ from the project.
    4. Warn about project files git sees as changed that no review lists.
    """
    result = CheckResult()
    # step 1
    try:
        context = open_review(project, number)
    except AppError as error:
        result.errors.append(error.detail)
        return result
    review = context.store.load(context.review_path).review
    workspace = context.workspace
    # step 2
    for step in review.steps:
        if workspace.read_from_project_files(step.file) is None:
            result.errors.append(f"step '{step.id}': no file at {workspace.project_files_path(step.file)}")
    for test in review.tests:
        source = workspace.read_from_project_files(test.file)
        if source is None or _cut(source, test.name) is None:
            result.errors.append(f"test '{test.name}': not found in {workspace.project_files_path(test.file)}")
    # step 3
    listed = _listed_files(context.store)
    for path in workspace.files_in_project_files():
        if path not in listed and workspace.step_state(path) != "same":
            result.warnings.append(f"not listed in any review: {path}")
    # step 4
    result.warnings.extend(_changed_outside(project, context.settings.ai_dir, listed, git or GitPorcelain()))
    if not result.errors:
        result.ok = f"OK, {len(review.steps)} steps, {len(review.tests)} tests"
    return result


def _cut(source: str, name: str) -> str | None:
    try:
        return find_test_function(source, name)
    except SyntaxError:
        return None  # a test file that isn't Python: its tests can't be found


def _listed_files(store: ReviewStore) -> set[str]:
    """The files of every step and test of every review that loads. A broken other review is skipped here."""
    listed: set[str] = set()
    for path in store.review_files():
        try:
            review: Review = store.load(path).review
        except AppError:
            continue
        for step in review.steps:
            listed.add(step.file)
        for test in review.tests:
            listed.add(test.file)
    return listed


def _changed_outside(project: Path, ai_dir: str, listed: set[str], git: GitStatus) -> list[str]:
    changed = git.changed_files(project)
    if changed is None:
        return ["not a git repo (or no git): skipped the check for files changed outside the review"]
    warnings: list[str] = []
    for path in changed:
        if path in listed or path.startswith((f"{ai_dir}/", ".change-review/")):
            continue
        warnings.append(f"changed outside the review: {path}")
    return warnings
