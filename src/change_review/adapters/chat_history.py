"""The chat of one change, kept between page loads: `.change-review/chat/004.jsonl`, one turn per line (PLAN M8).

`.change-review/` is in .gitignore (`init` adds it): the chat is yours, not the project's.
"""

from pathlib import Path

from change_review.core.chat_prompt import ChatTurn


class ChatHistory:
    def __init__(self, project: Path, change: str) -> None:
        self.path = project / ".change-review" / "chat" / f"{change}.jsonl"

    def read(self) -> list[ChatTurn]:
        if not self.path.is_file():
            return []
        turns: list[ChatTurn] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                turns.append(ChatTurn.model_validate_json(line))
        return turns

    def append(self, turns: list[ChatTurn]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            for turn in turns:
                file.write(turn.model_dump_json() + "\n")

    def clear(self) -> None:
        """/clear: the file stays, empty."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")
