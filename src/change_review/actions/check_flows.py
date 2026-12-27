"""The flow diagrams' part of `change-review check` (M38), used by `actions/check.py`.

Errors: what the page can't draw (two boxes with one id, an arrow to no box, a box on a file or lines that don't
exist, too many boxes, a long text). Warnings: no flow at all, a flow whose feature no question has,
a flow without its before / after (M39), a new or changed box without its purpose.
A box may point at a file the change didn't touch (`change: "same"`): the flow shows how the change meets it.
"""

from pathlib import Path

from change_review.core.models import Flow, FlowBox, Review

MAX_BOXES = 15  # more is a wall, not a picture: split the feature
MAX_TEXT = 60  # a box's text fits on two short lines
MAX_PURPOSE = 40  # a box's purpose fits on one short line under its text (M39)


def flow_errors(review: Review, folder: Path) -> list[str]:
    """Every flow's errors, `n` counted from 1: ['flow 1: arrow 2: no box "nope"']. Files are read from `folder`."""
    errors: list[str] = []
    for n, flow in enumerate(review.flows, start=1):
        errors.extend(_one_flow_errors(n, flow, folder))
    return errors


def flow_warnings(review: Review) -> list[str]:
    """Steps:
    1. No flow at all: the Diagram tab will be empty.
    2. A flow named after a feature no question has: its part and its flow won't match.
    3. A flow without before / after, or a new or changed box without a purpose: the diagram won't say why (M39).
    """
    # step 1
    if not review.flows:
        return ["no flows: the Diagram tab will have none"]
    # step 2
    features = {question.feature for question in review.questions}
    warnings: list[str] = []
    for n, flow in enumerate(review.flows, start=1):
        if flow.feature is not None and flow.feature not in features:
            warnings.append(f'flow {n}: feature "{flow.feature}" has no questions')
        # step 3
        if not flow.before or not flow.after:
            warnings.append(f"flow {n}: no before / after: the diagram won't say why the change is made")
        for box in flow.boxes:
            if box.change != "same" and not box.purpose:
                warnings.append(f'flow {n}: box "{box.id}" is {box.change} but has no purpose')
    return warnings


def _one_flow_errors(n: int, flow: Flow, folder: Path) -> list[str]:
    """Steps:
    1. Some boxes, not too many.
    2. Each id once, and each box's text short and its code real.
    3. Each arrow goes from a box to a box.
    """
    # step 1
    if not flow.boxes:
        return [f"flow {n}: no boxes"]
    errors: list[str] = []
    if len(flow.boxes) > MAX_BOXES:
        errors.append(f"flow {n}: {len(flow.boxes)} boxes, at most {MAX_BOXES}")
    # step 2
    seen: set[str] = set()
    for box in flow.boxes:
        if box.id in seen:
            errors.append(f'flow {n}: two boxes with the id "{box.id}"')
        seen.add(box.id)
        if len(box.text) > MAX_TEXT:
            errors.append(f'flow {n}: box "{box.id}": text over {MAX_TEXT} characters')
        if box.purpose is not None and len(box.purpose) > MAX_PURPOSE:
            errors.append(f'flow {n}: box "{box.id}": purpose over {MAX_PURPOSE} characters')
        errors.extend(_code_errors(n, box, folder))
    # step 3
    for place, arrow in enumerate(flow.arrows, start=1):
        for end in (arrow.from_, arrow.to):
            if end not in seen:
                errors.append(f'flow {n}: arrow {place}: no box "{end}"')
    return errors


def _code_errors(n: int, box: FlowBox, folder: Path) -> list[str]:
    """A box's `file` must exist in `folder` and its `lines` be in it: 'flow 1: box "pom": no file src/app/x.py'."""
    where = f'flow {n}: box "{box.id}"'
    if box.file is None:
        return [f"{where}: lines without a file"] if box.lines is not None else []
    path = folder / box.file
    if not path.is_file():
        return [f"{where}: no file {box.file}"]
    if box.lines is None:
        return []
    if len(box.lines) != 2:
        return [f"{where}: lines must be [first, last], got {box.lines}"]
    count = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
    first, last = box.lines
    if first < 1 or first > last:
        return [f"{where}: lines {first}-{last} are not a range in {box.file}: first >= 1, last >= first"]
    if last > count:
        return [f"{where}: lines {first}-{last} are past the end of {box.file} ({count} lines)"]
    return []
