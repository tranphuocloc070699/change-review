import pytest

from change_review.core.status import allowed_moves

pytestmark = pytest.mark.ai_generated


def test_allowed_moves_open_step() -> None:
    assert allowed_moves("open", "step") == ["accept", "typed", "reject"]


def test_allowed_moves_open_test_has_no_typed() -> None:
    assert allowed_moves("open", "test") == ["accept", "reject"]


def test_allowed_moves_after_a_decision_is_reopen() -> None:
    assert allowed_moves("rejected", "step") == ["reopen"]


def test_allowed_moves_read_only_is_empty() -> None:
    assert allowed_moves("open", "step", read_only=True) == []
