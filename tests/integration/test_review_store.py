import json
from pathlib import Path

import pytest

from change_review.adapters.review_store import ReviewStore
from helpers import NOTES

pytestmark = pytest.mark.ai_generated


def test_save_returns_the_new_version(project: Path, store: ReviewStore) -> None:
    path = project / NOTES / "004-maven-tests.review.json"
    loaded = store.load(path)
    loaded.review.steps[0].status = "accepted"

    new_version = store.save(path, loaded.review, loaded.version)

    assert new_version != loaded.version
    assert store.load(path).version == new_version


def test_save_writes_reason_and_edits(project: Path, store: ReviewStore) -> None:
    path = project / NOTES / "004-maven-tests.review.json"
    loaded = store.load(path)
    loaded.review.steps[2].status = "rejected"
    loaded.review.steps[2].reason = "too big"

    store.save(path, loaded.review, loaded.version)

    saved = json.loads(path.read_text())
    assert saved["steps"][2]["reason"] == "too big"
    assert saved["steps"][1]["edits"] == [{"by": "chat", "what": "use a small parser, not a regex"}]
