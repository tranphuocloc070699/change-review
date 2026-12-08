"""What every click sends with it: the version it is based on (`If-Match`, PLAN 2.2, RFC 9110 13.1.1) and the body.

Every write route takes the version with `Depends(if_match)`, so no route can forget it. No header -> 428.
"""

from typing import Annotated

from fastapi import Header
from pydantic import BaseModel

from change_review.core.errors import PreconditionRequired


def if_match(if_match: Annotated[str | None, Header()] = None) -> str:
    """'"3f2a9c41d07be815"' -> "3f2a9c41d07be815". The ETag is a quoted string; a weak one starts with W/."""
    if if_match is None:
        raise PreconditionRequired("Send If-Match with the version you loaded (the ETag of GET /api/review).")
    return if_match.strip().removeprefix("W/").strip('"')


class MoveBody(BaseModel):
    """The body of a step or test click. Only Reject uses it."""

    reason: str | None = None  # Reject's "Why? (optional)": "too big"
