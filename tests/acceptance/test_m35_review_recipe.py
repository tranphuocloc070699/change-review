"""M35 gate: `init` adds a `review` recipe to a justfile the project has (PLAN section 7, M35). It never adds a `test`
recipe and never makes a justfile, so M33's choice of test command stays the same; `off` takes the recipe out."""

import shutil
import subprocess
from pathlib import Path

import pytest

from helpers import run_cli

pytestmark = pytest.mark.ai_generated

OWN = "# my recipes\ntest:\n    pytest\n"


# A35.1
def test_init_adds_review_recipe(tmp_path: Path) -> None:
    (tmp_path / "justfile").write_text(OWN)

    result = run_cli(tmp_path, ["init"])

    text = (tmp_path / "justfile").read_text()
    assert text.startswith(OWN)
    assert "review *args:\n    change-review open {{args}}\n" in text
    assert "added the review recipe to justfile" in result.stdout
    assert 'test_command = ["just", "test"]' in (tmp_path / "change-review.toml").read_text()
    if shutil.which("just"):
        summary = subprocess.run(["just", "--summary"], cwd=tmp_path, capture_output=True, text=True, check=True)
        assert summary.stdout.split() == ["review", "test"]


# A35.2
def test_init_keeps_own_review_recipe(tmp_path: Path) -> None:
    own = "review:\n    echo mine\n"
    (tmp_path / "justfile").write_text(own)

    run_cli(tmp_path, ["init"])
    result = run_cli(tmp_path, ["init"])

    assert (tmp_path / "justfile").read_text() == own
    assert "kept the review recipe in justfile" in result.stdout


# A35.3
def test_init_makes_no_justfile(tmp_path: Path) -> None:
    result = run_cli(tmp_path, ["init"])

    assert result.returncode == 0
    assert not (tmp_path / "justfile").exists()
    assert "review recipe" not in result.stdout


# A35.4
def test_off_removes_review_recipe(tmp_path: Path) -> None:
    (tmp_path / "Justfile").write_text(OWN)

    run_cli(tmp_path, ["init"])
    result = run_cli(tmp_path, ["off"])

    assert (tmp_path / "Justfile").read_text() == OWN
    assert "removed the review recipe from Justfile" in result.stdout
