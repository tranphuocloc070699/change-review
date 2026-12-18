"""Which disk changes the page announces (M26, M27): same bytes, and paths nobody watches stay quiet."""

from pathlib import Path

import pytest

from change_review.actions.disk_changes import Watched, fingerprints, outside_changes, watched_files
from change_review.actions.sources import open_work
from helpers import NOTES

pytestmark = pytest.mark.ai_generated


def test_watched_files_kinds(project: Path) -> None:
    context = open_work(project).context

    watched = watched_files(context)

    assert watched[(project / "src/app/maven.py").resolve()] == Watched("src/app/maven.py", "file")
    assert watched[(project / NOTES / "004-maven-tests.review.json").resolve()].kind == "review"
    assert (project / "tests/test_existing.py").resolve() not in watched  # not changed


def test_same_bytes_are_quiet(project: Path) -> None:
    context = open_work(project).context
    watched = watched_files(context)
    seen = fingerprints(watched)
    mine = project / "src/app/maven.py"

    mine.write_bytes(mine.read_bytes())  # a touch: an event, but the same text
    quiet = outside_changes({mine}, watched, seen)
    mine.write_text("# typed by hand\n")
    news = outside_changes({mine}, watched, seen)
    again = outside_changes({mine}, watched, seen)  # the same edit reported twice

    assert quiet == []
    assert news == [Watched("src/app/maven.py", "file")]
    assert again == []


def test_unwatched_paths_are_quiet(project: Path) -> None:
    context = open_work(project).context
    watched = watched_files(context)
    noise = project / ".change-review/x.tmp"
    noise.parent.mkdir(exist_ok=True)
    noise.write_text("half")

    found = outside_changes({noise}, watched, fingerprints(watched))

    assert found == []


def test_a_deleted_file_is_news(project: Path) -> None:
    context = open_work(project).context
    watched = watched_files(context)
    seen = fingerprints(watched)
    mine = project / "src/app/base.py"

    mine.unlink()

    assert outside_changes({mine}, watched, seen) == [Watched("src/app/base.py", "file")]
