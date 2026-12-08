"""The status rules: which move takes a step or a test from one status to the next (PLAN 2.3).

One table for each kind. `move()` checks a click against it; `allowed_moves()` tells the page which buttons to show.
Both read the same table, so the page and the server can't disagree.
"""

from typing import Literal

from change_review.core.errors import IllegalMove
from change_review.core.models import Status

Move = Literal["accept", "typed", "reject", "reopen"]
Kind = Literal["step", "test"]

# (status now, move) -> status after
STEP_MOVES: dict[tuple[Status, Move], Status] = {
    ("open", "accept"): "accepted",
    ("open", "typed"): "typed",
    ("open", "reject"): "rejected",
    ("accepted", "reopen"): "open",
    ("typed", "reopen"): "open",
    ("rejected", "reopen"): "open",
}

# Same as steps, without "typed": you don't type a test by hand, Accept writes it.
TEST_MOVES: dict[tuple[Status, Move], Status] = {
    ("open", "accept"): "accepted",
    ("open", "reject"): "rejected",
    ("accepted", "reopen"): "open",
    ("rejected", "reopen"): "open",
}


def move(status: Status, move_name: Move, kind: Kind) -> Status:
    """The status after this move, or IllegalMove when the table has no such row."""
    table = _table(kind)
    key = (status, move_name)  # ("accepted", "reject")
    if key not in table:
        raise IllegalMove(f"Can't {move_name} a {kind} that is {status}.")
    return table[key]


def allowed_moves(status: Status, kind: Kind, read_only: bool = False) -> list[Move]:
    """The moves the page may offer now: ["accept", "typed", "reject"] for an open step, [] for an old change."""
    if read_only:
        return []
    moves: list[Move] = []
    for from_status, move_name in _table(kind):
        if from_status == status:
            moves.append(move_name)
    return moves


def reason_after(move_name: Move, reason: str | None) -> str | None:
    """The reason a step or test keeps after a move: Reject keeps the text ("  too big " -> "too big", blank -> None);
    every other move clears it (Undo forgets why you rejected)."""
    if move_name != "reject" or reason is None:
        return None
    text = reason.strip()
    return text or None


def _table(kind: Kind) -> dict[tuple[Status, Move], Status]:
    if kind == "step":
        return STEP_MOVES
    return TEST_MOVES
