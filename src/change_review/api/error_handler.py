"""The one place that turns an error into an HTTP answer (PLAN 2.8).

Every error answer has the RFC 9457 shape, `application/problem+json`:
{"type": "about:blank", "title": "Not Found", "status": 404, "detail": "No review file for change 009 in ..."}
"""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from change_review.core.errors import (
    AppError,
    Conflict,
    Forbidden,
    InvalidInput,
    NotFound,
    PreconditionRequired,
    Unauthorized,
)

# Error kind -> HTTP status. A specific error (ReviewNotFound) is found through its kind (NotFound).
STATUS_OF_KIND: dict[type[AppError], int] = {
    NotFound: 404,
    Conflict: 409,
    InvalidInput: 422,
    PreconditionRequired: 428,
    Unauthorized: 401,
    Forbidden: 403,
}


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(HTTPException, _http_error)


def problem(status: int, detail: str) -> JSONResponse:
    body = {
        "type": "about:blank",  # RFC 9457: no page that explains this error; `title` is the HTTP phrase
        "title": HTTPStatus(status).phrase,  # "Not Found"
        "status": status,
        "detail": detail,
    }
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


def _app_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, AppError)
    return problem(_status_of(error), error.detail)


def _http_error(request: Request, error: Exception) -> JSONResponse:
    # FastAPI's own errors (an unknown path: 404) get the same shape.
    assert isinstance(error, HTTPException)
    return problem(error.status_code, str(error.detail))


def _status_of(error: AppError) -> int:
    for kind, status in STATUS_OF_KIND.items():
        if isinstance(error, kind):
            return status
    return 500  # an AppError without a kind: a bug in our code
