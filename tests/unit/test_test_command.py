"""pin_just: a `just` command gets the justfile and the folder to run in (M17); any other command stays as it is."""

from pathlib import Path

import pytest

from change_review.core.test_command import pin_just

pytestmark = pytest.mark.ai_generated

ROOT = Path("/p/justfile")
AI = Path("/p/docs/project-files")


def test_pin_just_adds_justfile_and_folder() -> None:
    pinned = pin_just(["just", "test"], ROOT, AI)

    assert pinned == ["just", "--justfile", "/p/justfile", "--working-directory", "/p/docs/project-files", "test"]


def test_pin_just_knows_just_by_its_file_name() -> None:
    assert pin_just(["/opt/homebrew/bin/just", "test"], ROOT, AI)[1] == "--justfile"


@pytest.mark.parametrize(
    "command",
    [
        ["python", "-m", "pytest"],
        ["just", "--justfile", "x", "test"],
        ["just", "-f", "x", "test"],
        ["just", "--working-directory", "x", "test"],
        ["just", "-d", "x", "test"],
        ["just", "--justfile=x", "test"],
    ],
)
def test_pin_just_leaves_other_commands_alone(command: list[str]) -> None:
    assert pin_just(command, ROOT, AI) == command
