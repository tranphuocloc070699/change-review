"""GET /api/map, GET /api/questions, POST /api/questions/{n}/answer: the Diagram tab (PLAN 6.4, M18)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from change_review.actions.check_answer import QuestionView, check_answer, list_questions
from change_review.actions.file_map import FileMap, file_map
from change_review.api.deps import AppDeps, get_deps
from change_review.core.answer_reply import AnswerView

router = APIRouter()


class AnswerBody(BaseModel):
    picked: list[int] = []  # [0]: the choices picked, for a question with choices
    order: list[int] = []  # [2, 0, 1]: the shown workflow steps by place, in your order, for a workflow question


# Plain `def`s: they read files, so FastAPI runs them in a thread.
@router.get("/map", response_model=FileMap)
def get_map(deps: Annotated[AppDeps, Depends(get_deps)]) -> FileMap:
    return file_map(deps.shown())


@router.get("/questions", response_model=list[QuestionView])
def get_questions(deps: Annotated[AppDeps, Depends(get_deps)]) -> list[QuestionView]:
    return list_questions(deps.shown())


@router.post("/questions/{n}/answer", response_model=AnswerView)
def post_answer(n: int, body: AnswerBody, deps: Annotated[AppDeps, Depends(get_deps)]) -> AnswerView:
    return check_answer(deps.shown(), n, body.picked, body.order)  # 404, 422
