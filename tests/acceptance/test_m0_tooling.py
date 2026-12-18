"""M0 gate: the repo, the package and the tooling are in place (PLAN section 7, M0).

These tests run real commands (`uv`, `just`) in the repo folder, the same way you would type them.
"""

import re
import subprocess
import zipfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.ai_generated

# "/Users/you/.../change-review"
REPO = Path(__file__).resolve().parents[2]

RECIPES = [
    "default",
    "setup",
    "web",
    "dev",
    "test",
    "test-fast",
    "lint",
    "web-lint",
    "web-test",
    "web-build",
    "gen-types",
    "types-check",
    "schema",
    "check",
]


def test_version_command() -> None:
    result = subprocess.run(
        ["uv", "run", "change-review", "--version"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"change-review {_version_in_source()}"  # "change-review 0.1.1"


def test_package_imports() -> None:
    import change_review

    assert change_review.__version__ == _version_in_source()
    assert re.fullmatch(r"\d+\.\d+\.\d+", change_review.__version__)  # "0.1.1": `just release` bumps it


def _version_in_source() -> str:
    """The version `just release` wrote: "0.1.1", from `__version__ = "0.1.1"` in src/change_review/__init__.py."""
    text = (REPO / "src/change_review/__init__.py").read_text()
    found = re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE)
    assert found is not None
    return found.group(1)


def test_wheel_has_page(tmp_path: Path) -> None:
    page = REPO / "src/change_review/web_dist/index.html"
    assert page.is_file(), "run `just web-build` first"

    subprocess.run(
        ["uv", "build", "--wheel", "-o", str(tmp_path)],
        cwd=REPO,
        check=True,
        capture_output=True,
        timeout=120,
    )

    # "change_review-0.1.0-py3-none-any.whl"
    wheel = next(tmp_path.glob("*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
    assert "change_review/web_dist/index.html" in names


def test_gitignore_lines() -> None:
    gitignore = (REPO / ".gitignore").read_text()

    for line in ["web_dist", ".venv", "node_modules", ".change-review"]:
        assert line in gitignore, f"{line} is not in .gitignore"


def test_justfile_recipes() -> None:
    result = subprocess.run(
        ["just", "--summary"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    )

    # "check default dev gen-types ..."
    found = result.stdout.split()
    for recipe in RECIPES:
        assert recipe in found, f"recipe `{recipe}` is missing"
