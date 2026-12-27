"""GET /api/flows, GET /api/questions, POST /api/questions/{n}/answer: the Diagram tab (PLAN 6.4, M18, M38)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from change_review.actions.check_answer import QuestionView, check_answer, list_questions
from change_review.actions.flows import list_flows
from change_review.api.deps import AppDeps, get_deps
from change_review.core.answer_reply import AnswerView
from change_review.core.models import Flow

router = APIRouter()


class AnswerBody(BaseModel):
    picked: list[int] = []  # [0]: the choices picked, for a question with choices
    order: list[int] = []  # [2, 0, 1]: the shown workflow steps by place, in your order, for a workflow question


# Plain `def`s: they read files, so FastAPI runs them in a thread.
@router.get("/flows", response_model=list[Flow])
def get_flows(deps: Annotated[AppDeps, Depends(get_deps)]) -> list[Flow]:
    return list_flows(deps.shown())


@router.get("/questions", response_model=list[QuestionView])
def get_questions(deps: Annotated[AppDeps, Depends(get_deps)]) -> list[QuestionView]:
    return list_questions(deps.shown())


@router.post("/questions/{n}/answer", response_model=AnswerView)
def post_answer(n: int, body: AnswerBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> AnswerView:
    return check_answer(deps.shown(), n, body.picked, body.order)  # 404, 422
