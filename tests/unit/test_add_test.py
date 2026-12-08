"""add_test's edges: aliased imports, async tests, a missing test, a custom mark."""

import ast

import pytest

from change_review.core.errors import ActionRefused
from change_review.core.test_source import add_test

pytestmark = pytest.mark.ai_generated

AI = """import json as j
import os
from pathlib import Path as P


async def test_async():
    assert j.dumps({})


def test_path():
    assert P(".")
"""


def test_only_the_imports_the_test_uses() -> None:
    result = add_test(AI, "def test_old():\n    pass\n", "test_async")

    assert "import json as j" in result.text
    assert "import os" not in result.text
    assert "from pathlib import Path as P" not in result.text


def test_async_test_gets_the_mark() -> None:
    result = add_test(AI, None, "test_async")

    assert "@pytest.mark.ai_generated\nasync def test_async():" in result.text
    assert result.text.startswith("import pytest\n")
    ast.parse(result.text)


def test_custom_mark_name() -> None:
    result = add_test(AI, None, "test_path", mark="needs_review")

    assert "@pytest.mark.needs_review\ndef test_path():" in result.text


def test_missing_test_is_refused() -> None:
    with pytest.raises(ActionRefused, match="test_nope"):
        add_test(AI, None, "test_nope", file="tests/test_x.py")


def test_new_file_keeps_two_blank_lines_at_most() -> None:
    result = add_test(AI, None, "test_path")

    assert "\n\n\n\n" not in result.text
    assert result.text.endswith("assert P('.')\n") or result.text.endswith('assert P(".")\n')
