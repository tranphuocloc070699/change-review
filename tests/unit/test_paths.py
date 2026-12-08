import pytest

from change_review.core.paths import is_in_git_folder, is_inside

pytestmark = pytest.mark.ai_generated


@pytest.mark.parametrize("path", ["src/app/base.py", "src/app/../app/base.py", "tests/test_x.py"])
def test_is_inside_accepts_project_paths(path: str) -> None:
    assert is_inside(path)


@pytest.mark.parametrize("path", ["../secret.py", "/etc/hosts", "src/../../secret.py"])
def test_is_inside_refuses_paths_outside(path: str) -> None:
    assert not is_inside(path)


GIT_PATHS = [".git/config", ".GIT/config", ".Git/hooks/pre-commit", "vendor/lib/.git/config", ".git"]


@pytest.mark.parametrize("path", GIT_PATHS)
def test_is_in_git_folder_finds_git_paths(path: str) -> None:
    assert is_in_git_folder(path)


@pytest.mark.parametrize("path", ["src/app/base.py", ".gitignore", ".github/workflows/ci.yml", "docs/git/notes.md"])
def test_is_in_git_folder_leaves_other_paths(path: str) -> None:
    assert not is_in_git_folder(path)
