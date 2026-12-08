"""Save the chat settings from the gear menu into change-review.toml, keeping your comments and other settings."""

from pathlib import Path

import tomlkit

from change_review.settings import FILE_NAME


def save_chat_settings(project: Path, agent: str, command: list[str], prompt: str | None) -> None:
    """Set `[chat]` agent, command and prompt. tomlkit keeps the rest of the file as it was, comments included."""
    path = project / FILE_NAME
    document = tomlkit.parse(path.read_text(encoding="utf-8")) if path.exists() else tomlkit.document()
    if "chat" not in document:
        document["chat"] = tomlkit.table()
    chat = document["chat"]
    chat["agent"] = agent  # type: ignore[index]
    chat["command"] = command  # type: ignore[index]
    if prompt is None:
        chat.pop("prompt", None)  # type: ignore[union-attr]
    else:
        chat["prompt"] = tomlkit.string(prompt, multiline="\n" in prompt)  # type: ignore[index]
    path.write_text(tomlkit.dumps(document), encoding="utf-8")
