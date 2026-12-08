"""Settings from the project's change-review.toml. Every field is optional (PLAN 6.2).

The defaults are test-manager's habits, so a project that works like test-manager needs no file at all.
Used by the store (where review files live) and later by the server, the test runner and the chat.
"""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from change_review.core.errors import BadSettings

FILE_NAME = "change-review.toml"


class ChatSettings(BaseModel):
    # A typo like `agnet = "claude"` is an error, not a setting that silently does nothing.
    model_config = ConfigDict(extra="forbid")

    agent: str = "agy"  # agy | claude | gemini | codex | other
    command: list[str] = ["agy", "--mode", "accept-edits", "-p", "{prompt}"]  # {prompt} is replaced
    timeout: int = 300  # seconds
    prompt: str | None = None  # None = the default text (comes with the chat in M8)


class TerminalSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: list[str] | None = None  # None = your shell, $SHELL (M13)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_dir: str = "docs/project-files"  # where the AI writes its version of each file
    notes_dir: str = "docs/project-files/changes"  # where 004-*.md and 004-*.review.json live
    test_command: list[str] = ["just", "test"]
    test_timeout: int = 600
    test_mark: str = "ai_generated"
    goal_files: list[str] = ["docs/pieces/README.md"]
    chat: ChatSettings = ChatSettings()
    terminal: TerminalSettings = TerminalSettings()


def load_settings(project: Path) -> Settings:
    """Read change-review.toml from the project folder, or use the defaults when there is none.

    Steps:
    1. No file -> all defaults.
    2. Parse the TOML text into a dict.
    3. Check it against Settings; a missing field takes its default.
    """
    # step 1
    path = project / FILE_NAME  # "/work/test-manager/change-review.toml"
    if not path.is_file():
        return Settings()
    # step 2
    try:
        text = path.read_text(encoding="utf-8")  # TOML is always UTF-8, whatever the computer's own encoding is
    except UnicodeDecodeError as error:
        raise BadSettings(f"{FILE_NAME} is not UTF-8 text: {error}") from error
    try:
        data = tomllib.loads(text)  # {"ai_dir": "ai"}
    except tomllib.TOMLDecodeError as error:
        raise BadSettings(f"{FILE_NAME} is not valid TOML: {error}") from error
    # step 3
    try:
        return Settings.model_validate(data)
    except ValidationError as error:
        raise BadSettings(f"{FILE_NAME}: {_first_problem(error)}") from error


def _first_problem(error: ValidationError) -> str:
    problem = error.errors()[0]
    where = ".".join(str(part) for part in problem["loc"])  # "chat.agnet"
    return f"{where}: {problem['msg']}"
