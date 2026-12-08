"""summarize and last_lines: pytest's framed line, no summary word, empty output."""

import pytest

from change_review.core.run_summary import last_lines, summarize

pytestmark = pytest.mark.ai_generated


def test_framed_pytest_line() -> None:
    assert summarize("..\n===== 2 passed in 0.01s =====\n") == "2 passed in 0.01s"


def test_last_matching_line_wins() -> None:
    output = "test_a failed earlier\nsome trace\n1 failed, 3 passed in 0.2s\n\n"

    assert summarize(output) == "1 failed, 3 passed in 0.2s"


def test_no_summary_word_gives_last_line() -> None:
    assert summarize("building...\ndone\n") == "done"


def test_no_output() -> None:
    assert summarize("  \n") == "(no output)"


def test_short_output_is_kept_whole() -> None:
    assert last_lines("a\nb", keep=300) == "a\nb"
