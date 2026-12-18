"""Found 2026-12-18: with no [chat] choice, the chat uses the first agent that can run here, not always `agy`."""

import shutil

import pytest

from change_review.actions.agent_pick import chat_in_use
from change_review.settings import ChatSettings

pytestmark = pytest.mark.ai_generated


def only_on_path(monkeypatch: pytest.MonkeyPatch, programs: set[str]) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}" if name in programs else None)
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def test_no_choice_takes_first_ready_agent(monkeypatch: pytest.MonkeyPatch) -> None:
    only_on_path(monkeypatch, {"gemini"})

    chat = chat_in_use(ChatSettings())

    assert chat.agent == "gemini"
    assert chat.command == ["gemini", "--acp"]


def test_your_choice_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    only_on_path(monkeypatch, {"gemini"})

    chat = chat_in_use(ChatSettings(agent="agy"))

    assert chat.agent == "agy"


def test_a_prompt_alone_is_no_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    only_on_path(monkeypatch, {"gemini"})

    chat = chat_in_use(ChatSettings(prompt="Be short."))

    assert chat.agent == "gemini"
    assert chat.prompt == "Be short."


def test_none_ready_keeps_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    only_on_path(monkeypatch, set())

    assert chat_in_use(ChatSettings()).agent == "agy"
