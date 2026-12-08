"""The layer scanner itself: it must catch a bad import, or A1.15 proves nothing."""

from pathlib import Path

import pytest

from helpers import layer_breaks

pytestmark = pytest.mark.ai_generated


def test_layer_breaks_finds_core_importing_adapters(tmp_path: Path) -> None:
    package = tmp_path / "change_review"
    (package / "core").mkdir(parents=True)
    (package / "core/status.py").write_text("from change_review.adapters.review_store import find_review\n")

    breaks = layer_breaks(package)

    assert breaks == ["core/status.py: core imports change_review.adapters.review_store"]


def test_layer_breaks_finds_subprocess_in_core(tmp_path: Path) -> None:
    package = tmp_path / "change_review"
    (package / "core").mkdir(parents=True)
    (package / "core/report.py").write_text("import subprocess\n")

    breaks = layer_breaks(package)

    assert breaks == ["core/report.py: core imports subprocess"]


def test_layer_breaks_allows_adapters_using_core(tmp_path: Path) -> None:
    package = tmp_path / "change_review"
    (package / "adapters").mkdir(parents=True)
    (package / "adapters/store.py").write_text("from change_review.core.models import Review\n")

    breaks = layer_breaks(package)

    assert breaks == []
