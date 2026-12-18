"""Settings from the project's change-review.toml. Every field is optional (PLAN 6.2).

The defaults are test-manager's habits, so a project that works like test-manager needs no file at all.
Used by the store (where review files live) and later by the server, the test runner and the chat.
"""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from change_review.core.agents import AgentKind, AgentSetup
from change_review.core.errors import BadSettings
from change_review.core.paths import is_inside

FILE_NAME = "change-review.toml"


class ChatSettings(BaseModel):
    # A typo like `agnet = "claude"` is an error, not a setting that silently does nothing.
    model_config = ConfigDict(extra="forbid")

    agent: str = "agy"  # a name of core/agents.py's table ("gemini", "anthropic-api"), or "other"
    kind: AgentKind = "command"  # M34: "acp" | "api" | "command"
    command: list[str] = ["agy", "--mode", "accept-edits", "-p", "{prompt}"]  # {prompt} is replaced
    model: str | None = None  # M34, `api`: "anthropic:claude-sonnet-5-5"
    base_url: str | None = None  # M34, `api`: another server, "http://localhost:11434"
    timeout: int = 300  # seconds
    prompt: str | None = None  # None = the default text (comes with the chat in M8)

    def setup(self) -> AgentSetup:
        """What the chat starts (M34)."""
        return AgentSetup(kind=self.kind, command=self.command, model=self.model, base_url=self.base_url)


class TerminalSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: list[str] | None = None  # None = your shell, $SHELL (M13)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_dir: str | None = None  # unused since M27 (no AI copies any more); kept so an old change-review.toml still loads
    notes_dir: str = "docs/project-files/changes"  # where the agent writes 004-*.md and 004-*.review.json
    test_command: list[str] | None = None  # None: Run tests finds it from the project's files (M33)
    test_folder: str = "."  # where the tests run, from the project: "." = the root, "backend" = a subfolder (M16)
    test_timeout: int = 600
    test_mark: str = "ai_generated"
    goal_files: list[str] = ["docs/pieces/README.md"]
    chat: ChatSettings = ChatSettings()
    terminal: TerminalSettings = TerminalSettings()

    @field_validator("test_folder")
    @classmethod
    def _inside_project(cls, folder: str) -> str:
        if not is_inside(folder):
            raise ValueError(f"{folder!r} is outside the project")
        return folder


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
