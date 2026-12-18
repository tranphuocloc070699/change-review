"""The last answer to each question of a change: `.change-review/answers/004.json` (M18).

Kept with the question's text, so an answer to a question the agent has rewritten since is not shown as its answer.
`.change-review/` is in .gitignore (`init` adds it): your answers are yours, not the project's.
"""

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from change_review.core.answer_reply import AnswerView


class SavedAnswer(BaseModel):
    question: str  # the question's text when you answered it
    answer: AnswerView


class AnswerStore:
    def __init__(self, project: Path, change: str) -> None:
        self.path = project / ".change-review" / "answers" / f"{change}.json"

    def read(self) -> dict[int, SavedAnswer]:
        """{1: SavedAnswer, 3: ...}. A missing or broken file reads as no answers (they are only a convenience)."""
        if not self.path.is_file():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        saved: dict[int, SavedAnswer] = {}
        for key, value in raw.items():
            try:
                saved[int(key)] = SavedAnswer.model_validate(value)
            except (ValueError, ValidationError):
                continue
        return saved

    def save(self, n: int, question: str, answer: AnswerView) -> None:
        """Replace question `n`'s last answer."""
        saved = self.read()
        saved[n] = SavedAnswer(question=question, answer=answer)
        raw: dict[str, object] = {}
        for key in sorted(saved):
            raw[str(key)] = saved[key].model_dump(mode="json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
