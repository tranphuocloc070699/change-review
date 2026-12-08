"""find_test_function: the edges A2.1 and A2.2 don't cover."""

import pytest

from change_review.core.test_source import find_test_function

pytestmark = pytest.mark.ai_generated


def test_find_test_function_without_decorator() -> None:
    source = "def test_a():\n    pass\n\n\ndef test_b():\n    pass\n"

    code = find_test_function(source, "test_b")

    assert code == "def test_b():\n    pass\n"


def test_find_test_function_async() -> None:
    source = "import pytest\n\n\n@pytest.mark.anyio\nasync def test_a():\n    pass\n"

    code = find_test_function(source, "test_a")

    assert code == "@pytest.mark.anyio\nasync def test_a():\n    pass\n"


def test_find_test_function_skips_methods() -> None:
    source = "class TestX:\n    def test_a(self):\n        pass\n"

    code = find_test_function(source, "test_a")

    assert code is None
