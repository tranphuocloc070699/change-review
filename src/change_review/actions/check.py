"""`change-review check 004`: the agent checks its review file before it says a change is ready (piece 6, M27).

Errors (exit 1) are things the page can't show: a broken file, a question or a line note on a file or a line that
doesn't exist, a question that can't be answered by picking or ordering, a part with more than 8 questions (M31).
Warnings (exit 0): a note on a file git doesn't see as changed (the page won't show it), no questions at all, and the
M31 hints: a part whose first question is not the goal one, a changed file with logic and no question, 4 features or
more, a question with no feature next to ones with a feature. The flow diagrams (M38) are checked in
`check_flows.py`. A check with no error takes a photo of the
folder (M28). `review_errors` is also what the agent's on-demand notes must pass (M29).
"""

from dataclasses import dataclass, field
from pathlib import Path

from change_review.actions.check_flows import flow_errors, flow_warnings
from change_review.actions.photos import take_photo
from change_review.adapters.git_repo import GitRepo
from change_review.adapters.review_store import find_review, load_review, newest_review
from change_review.core.errors import AppError
from change_review.core.logic import has_logic
from change_review.core.models import Question, Review
from change_review.settings import load_settings

MAX_QUESTIONS = 10  # a review file with no feature (before M31): about 10 minutes of quiz (lessons/07)
MAX_PART = 8  # questions of one feature's part (M31): one short sitting
MANY_FEATURES = 4  # from here, `check` suggests splitting the photo (M31)
OTHER = "Other"  # the part of the questions with no feature, when others have one (M31)
MIN_CHOICES = 2
MAX_CHOICES = 6
MIN_STEPS = 3  # a workflow of 2 steps is a coin toss
MAX_STEPS = 8


@dataclass
class CheckResult:
    errors: list[str] = field(
        default_factory=list
    )  # ["question 2: lines 40-44 are past the end of src/app.py (14 lines)"]
    warnings: list[str] = field(default_factory=list)  # ["src/app/old.py has notes but is not changed since HEAD"]
    ok: str | None = None  # "OK, 6 questions, 9 line notes" when there is no error

    def lines(self) -> list[str]:
        lines = list(self.errors)
        for warning in self.warnings:
            lines.append(f"warning: {warning}")
        if self.ok is not None:
            lines.append(self.ok)
        return lines


def check_change(project: Path, number: str | None) -> CheckResult:
    """Steps:
    1. Find the review file (the number, or the newest) and load it: bad JSON or shape -> one error, and stop.
    2. Every file a question or a line note names must exist, and their lines must be in it.
    3. Each question has choices that fit its `correct` and `pick`, or workflow steps to put in order.
    4. Warn about notes on files git doesn't see as changed since HEAD, about a change with no questions, and about
       how the questions teach the change (M31).
    5. No error: take a photo of the folder (M28), "photo 004"; when git can't, a warning says why.
    """
    result = CheckResult()
    # step 1
    try:
        settings = load_settings(project)
        path = newest_review(project, settings) if number is None else find_review(project, settings, number)
        review = load_review(path)
    except AppError as error:
        result.errors.append(error.detail)
        return result
    # steps 2 and 3
    result.errors.extend(review_errors(review, project))
    # step 4
    result.warnings.extend(_unchanged_files(project, _line_counts(project, review)))
    if not review.questions:
        result.warnings.append("no questions: the Diagram tab will have none")
    result.warnings.extend(_part_warnings(review))
    result.warnings.extend(_files_without_questions(project, review))
    result.warnings.extend(flow_warnings(review))
    if result.errors:
        return result
    # step 5
    ok = f"OK, {len(review.questions)} questions, {len(review.line_notes)} line notes"
    try:
        ok = f"{ok}, {take_photo(project, review.change)}"
    except AppError as error:
        result.warnings.append(f"no photo: {error.detail}")
    result.ok = ok
    return result


def review_errors(review: Review, folder: Path) -> list[str]:
    """What the page can't show in `review`, with the files read from `folder` (the project, or a worktree): steps 2
    and 3 of `check_change`. [] when it is fine."""
    line_counts = _line_counts(folder, review)
    return [
        *_question_errors(review, line_counts),
        *_line_note_errors(review, line_counts),
        *flow_errors(review, folder),
    ]


def _line_counts(folder: Path, review: Review) -> dict[str, int | None]:
    """How many lines each file the notes name has in `folder`: {"src/app/maven.py": 14}; None = no such file."""
    counts: dict[str, int | None] = {}
    paths = [question.file for question in review.questions] + [note.file for note in review.line_notes]
    for path in paths:
        file = folder / path
        counts[path] = len(file.read_text(encoding="utf-8", errors="replace").splitlines()) if file.is_file() else None
    return counts


def _question_errors(review: Review, line_counts: dict[str, int | None]) -> list[str]:
    errors = _count_errors(review)
    for n, question in enumerate(review.questions, start=1):
        # step 3
        errors.extend(_choice_errors(n, question))
        count = line_counts[question.file]
        if count is None:
            errors.append(f"question {n}: no file {question.file}")
            continue
        first, last = question.lines
        if first < 1 or first > last:
            errors.append(
                f"question {n}: lines {first}-{last} are not a range in {question.file}: first >= 1, last >= first"
            )
        elif last > count:
            errors.append(f"question {n}: lines {first}-{last} are past the end of {question.file} ({count} lines)")
    return errors


def _parts(review: Review) -> dict[str | None, list[int]]:
    """The questions' places by part, in the order the features first come: {"Tray menu": [1, 2], "Other": [3]}.

    No question has a feature (a file from before M31) -> one part, {None: [1, 2, 3]}.
    """
    named = False
    for question in review.questions:
        if question.feature is not None:
            named = True
    found: dict[str | None, list[int]] = {}
    for n, question in enumerate(review.questions, start=1):
        key = question.feature if question.feature is not None or not named else OTHER
        found.setdefault(key, []).append(n)
    if OTHER in found and None not in found:
        found[OTHER] = found.pop(OTHER)  # "Other" goes last
    return found


def _count_errors(review: Review) -> list[str]:
    """At most 10 questions in a file with no feature; with features, at most 8 in each part."""
    found = _parts(review)
    if None in found:
        count = len(review.questions)
        return [f"{count} questions, at most {MAX_QUESTIONS}"] if count > MAX_QUESTIONS else []
    errors: list[str] = []
    for feature, places in found.items():
        if len(places) > MAX_PART:
            errors.append(f'part "{feature}": {len(places)} questions, at most {MAX_PART}')
    return errors


def _part_warnings(review: Review) -> list[str]:
    """M31 hints for a file with features: the goal question first in each part, not too many features, and every
    question in a part.

    Steps:
    1. No feature anywhere (a file from before M31): no hint.
    2. Each named part starts with a `goal` question.
    3. 4 features or more: suggest splitting the photo.
    4. A question with no feature goes in the part "Other": say so.
    """
    # step 1
    found = _parts(review)
    if None in found:
        return []
    warnings: list[str] = []
    # step 2
    for feature, places in found.items():
        first = review.questions[places[0] - 1]
        if feature != OTHER and first.kind != "goal":
            warnings.append(f'part "{feature}": put the goal question first')
    # step 3
    features = [feature for feature in found if feature != OTHER]
    if len(features) >= MANY_FEATURES:
        warnings.append(f"{len(features)} features in one photo: consider splitting it")
    # step 4
    for n in found.get(OTHER, []):
        warnings.append(f'question {n} has no feature: it goes in a part "{OTHER}"')
    return warnings


def _files_without_questions(project: Path, review: Review) -> list[str]:
    """The changed files with logic that no question is about (M31): "src/app/__init__.py has no question".

    Steps:
    1. No questions at all: the warning "no questions" says it already.
    2. The files git sees as changed since HEAD, except deleted ones (nothing to ask about).
    3. Each one with logic and in no question's `file`.
    """
    # step 1
    if not review.questions:
        return []
    # step 2
    try:
        git = GitRepo(project)
        git.prefix()
        changed = git.changed_files("HEAD", None)
    except AppError:
        return []  # _unchanged_files says git is missing
    # step 3
    asked = {question.file for question in review.questions}
    warnings: list[str] = []
    for file in changed:
        path = project / file.path
        if file.kind == "deleted" or file.path in asked or not path.is_file():
            continue
        if has_logic(file.path, path.read_text(encoding="utf-8", errors="replace")):
            warnings.append(f"{file.path} has no question")
    return warnings


def _unchanged_files(project: Path, line_counts: dict[str, int | None]) -> list[str]:
    """The files with notes that git doesn't see as changed since HEAD: the page shows notes only on changed files."""
    try:
        git = GitRepo(project)
        git.prefix()
        changed = {file.path for file in git.changed_files("HEAD", None)}
    except AppError:
        return ["not a git repo (or no commit yet): skipped the check for unchanged files"]
    warnings: list[str] = []
    for path, count in line_counts.items():
        if count is not None and path not in changed:
            warnings.append(f"{path} has notes but is not changed since HEAD: the page won't show them")
    return warnings


def _choice_errors(n: int, question: Question) -> list[str]:
    """Every question is answered by picking or by ordering, so it has `choices` or `workflow`, not both.

    Steps:
    1. Neither or both -> one error, and stop.
    2. A workflow question: 3-8 steps, each one different; `correct` belongs to choices only.
    3. A question with choices: 2-6 of them, `correct` points at them, and a "one" question has exactly one right.
    """
    # step 1
    has_choices = bool(question.choices)
    has_workflow = bool(question.workflow)
    if not has_choices and not has_workflow:
        return [f"question {n}: no choices and no workflow; give it one of them (typed answers are gone)"]
    if has_choices and has_workflow:
        return [f"question {n}: both choices and workflow; give it one of them"]
    # step 2
    errors: list[str] = []
    if has_workflow:
        if len(question.workflow) < MIN_STEPS or len(question.workflow) > MAX_STEPS:
            errors.append(f"question {n}: {len(question.workflow)} workflow steps, need {MIN_STEPS}-{MAX_STEPS}")
        if len(set(question.workflow)) < len(question.workflow):
            errors.append(f"question {n}: two workflow steps have the same text")
        if question.correct:
            errors.append(f"question {n}: correct is set but there are no choices")
        return errors
    # step 3
    if len(question.choices) < MIN_CHOICES or len(question.choices) > MAX_CHOICES:
        errors.append(f"question {n}: {len(question.choices)} choices, need {MIN_CHOICES}-{MAX_CHOICES}")
    if not question.correct:
        errors.append(f"question {n}: choices but no correct")
    for place in question.correct:
        if place < 0 or place >= len(question.choices):
            errors.append(f"question {n}: correct {place} is not a choice (they go 0-{len(question.choices) - 1})")
    if question.pick == "one" and len(question.correct) > 1:
        errors.append(f'question {n}: pick "one" but {len(question.correct)} correct; use pick "many"')
    return errors


def _line_note_errors(review: Review, line_counts: dict[str, int | None]) -> list[str]:
    errors: list[str] = []
    seen: set[tuple[str, int]] = set()
    for line_note in review.line_notes:
        where = f"line note {line_note.file}:{line_note.line}"  # "line note src/app/maven.py:13"
        count = line_counts[line_note.file]
        if count is None:
            errors.append(f"{where}: no file {line_note.file}")
            continue
        if line_note.line < 1 or line_note.line > count:
            errors.append(f"{where}: past the end ({count} lines)")
        if (line_note.file, line_note.line) in seen:
            errors.append(f"{where}: two notes on one line")
        seen.add((line_note.file, line_note.line))
    return errors
