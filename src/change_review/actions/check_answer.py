"""The Diagram tab's questions, and checking an answer (M18).

Every answer is checked here, at once, with no agent: picked choices against `correct`, a workflow's order against
the order the AI wrote. A workflow's steps go to the page shuffled; the shuffle is the same on every call, so the
places the page sends back always mean the same steps.
"""

import random
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from change_review.actions.review_context import ReviewContext, load_change
from change_review.adapters.answer_store import AnswerStore
from change_review.core.answer_reply import AnswerView
from change_review.core.errors import BadPick, EmptyAnswer, QuestionNotFound
from change_review.core.models import Question, QuestionKind


class QuestionView(BaseModel):
    """A question as the page gets it: no `answer`, `common_mistake`, `correct` or `takeaway` before you answer (then in
    `last`)."""

    n: int  # 1: its place in review.json, from 1
    kind: QuestionKind
    file: str  # "src/app/maven.py"
    lines: list[int]  # [11, 14]: first and last line (a list: the page's typed client turns tuples into lists)
    question: str
    choices: list[str]  # empty: a workflow question
    pick: Literal["one", "many"]
    workflow: list[str]  # the steps, shuffled; empty: a question with choices
    feature: str | None  # "Tray menu opens Settings": its part (M31); None in an old review file
    last: AnswerView | None  # your last answer; None when there is none, or the question's text changed since


def list_questions(context: ReviewContext) -> list[QuestionView]:
    change = load_change(context)
    if change.review is None:
        return []
    saved = AnswerStore(context.project, context.state_key(change.number)).read()
    views: list[QuestionView] = []
    for n, question in enumerate(change.review.questions, start=1):
        last = saved.get(n)
        still_true = last is not None and last.question == question.question
        views.append(
            QuestionView(
                n=n,
                kind=question.kind,
                file=question.file,
                lines=list(question.lines),
                question=question.question,
                choices=question.choices,
                pick=question.pick,
                workflow=_shown_steps(question),
                feature=question.feature,
                # `correct` and `takeaway` from the question as it is now: an answer saved before they existed gets them
                last=last.answer.model_copy(update={"correct": list(question.correct), "takeaway": question.takeaway})
                if still_true and last is not None
                else None,
            )
        )
    return views


def check_answer(context: ReviewContext, n: int, picked: list[int], order: list[int]) -> AnswerView:
    """Steps:
    1. Find the question; an unknown one -> 404.
    2. Check the answer: the order for a workflow question, the picks for the others.
    3. Save it as question `n`'s last answer.
    """
    # step 1
    change = load_change(context)
    question = _question(change.review.questions if change.review else [], n, change.review_file)
    # step 2
    answer = _check_order(question, order) if question.workflow else _check_picked(question, picked)
    # step 3
    AnswerStore(context.project, context.state_key(change.number)).save(n, question.question, answer)
    return answer


def _check_picked(question: Question, picked: list[int]) -> AnswerView:
    """Right when the picks are exactly the `correct` ones.

    Steps:
    1. Refuse no pick, a pick the question doesn't have, and two picks on a "one" question.
    2. Compare, and say why with the AI's own texts: the answer when right, the common mistake when wrong.
    """
    # step 1
    chosen = sorted(set(picked))  # [0, 2]
    if not chosen:
        raise EmptyAnswer("Pick an answer first.")
    for place in chosen:
        if place < 0 or place >= len(question.choices):
            raise BadPick(f"No choice {place}: this question has {len(question.choices)}")
    if question.pick == "one" and len(chosen) > 1:
        raise BadPick("This question takes one choice")
    # step 2
    right = chosen == sorted(question.correct)
    texts = [question.choices[place] for place in chosen]
    return _verdict(question, right, text="; ".join(texts), picked=chosen, order=[])


def _check_order(question: Question, order: list[int]) -> AnswerView:
    """Right when the steps, in your order, are the workflow as the AI wrote it.

    Steps:
    1. Refuse no order, and an order that misses a step or names one twice: every shown place exactly once.
    2. Turn the places into steps and compare.
    """
    # step 1
    shown = _shown_steps(question)  # ["Return found, sorted", "Start with an empty list", ...]
    if not order:
        raise EmptyAnswer("Put the steps in order first.")
    if sorted(order) != list(range(len(shown))):
        raise BadPick(f"Give every step once: places 0-{len(shown) - 1}, got {order}")
    # step 2
    yours = [shown[place] for place in order]
    right = yours == question.workflow
    return _verdict(question, right, text=" → ".join(yours), picked=[], order=order)


def _verdict(question: Question, right: bool, text: str, picked: list[int], order: list[int]) -> AnswerView:
    return AnswerView(
        text=text,
        picked=picked,
        order=order,
        right=right,
        why=question.answer if right else question.common_mistake,
        answer=None if right else question.answer,
        correct=list(question.correct),
        lines=list(question.lines),
        at=datetime.now().isoformat(timespec="seconds"),
        takeaway=question.takeaway,
    )


def _shown_steps(question: Question) -> list[str]:
    """The workflow's steps in the order the page shows them: shuffled, never already right.

    Steps:
    1. Shuffle with the question's text as the seed: the same question gets the same shuffle on every call.
    2. A shuffle that came out in the right order moves its first step to the end.
    """
    # step 1
    steps = list(question.workflow)
    random.Random(question.question).shuffle(steps)
    # step 2
    if len(steps) > 1 and steps == question.workflow:
        steps = steps[1:] + steps[:1]
    return steps


def _question(questions: list[Question], n: int, review_file: str | None) -> Question:
    if n < 1 or n > len(questions):
        raise QuestionNotFound(f"No question {n} in {review_file or 'this change: it has no review file'}")
    return questions[n - 1]
