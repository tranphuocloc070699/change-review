from pathlib import Path

import pytest

from change_review.core.errors import BadSettings
from change_review.settings import load_settings

pytestmark = pytest.mark.ai_generated


def test_settings_typo_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "change-review.toml").write_text('[chat]\nagnet = "claude"\n')

    with pytest.raises(BadSettings) as error:
        load_settings(tmp_path)

    assert "chat.agnet" in str(error.value)


def test_settings_broken_toml(tmp_path: Path) -> None:
    (tmp_path / "change-review.toml").write_text("ai_dir = \n")

    with pytest.raises(BadSettings) as error:
        load_settings(tmp_path)

    assert "change-review.toml" in str(error.value)


def test_sample_project_settings(project: Path) -> None:
    settings = load_settings(project)

    assert settings.test_command[1].endswith("fake_tests.py")


def test_settings_not_utf8(tmp_path: Path) -> None:
    (tmp_path / "change-review.toml").write_bytes(b"\xff\xfe")

    with pytest.raises(BadSettings) as error:
        load_settings(tmp_path)

    assert "UTF-8" in str(error.value)
