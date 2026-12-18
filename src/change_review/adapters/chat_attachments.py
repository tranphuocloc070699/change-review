"""Files pasted or dropped into the chat (M16): `.change-review/chat/attachments/004/1-shot.png`.

The chat agent runs in the project folder, so the prompt names these paths and the agent reads the files itself.
"""

import re
from pathlib import Path

FOLDER = ".change-review/chat/attachments"


class ChatAttachments:
    def __init__(self, project: Path, change: str) -> None:
        self.project = project
        self.relative_folder = f"{FOLDER}/{change}"  # ".change-review/chat/attachments/004"

    def save(self, name: str, data: bytes) -> str:
        """Write the file under a new number and return its path from the project: ".../004/3-shot.png".

        The number keeps two pastes of "image.png" apart.
        """
        folder = self.project / self.relative_folder
        folder.mkdir(parents=True, exist_ok=True)
        number = len(list(folder.iterdir())) + 1
        path = f"{self.relative_folder}/{number}-{_safe(name)}"
        while (self.project / path).exists():  # a file was removed by hand: the count can repeat a number
            number += 1
            path = f"{self.relative_folder}/{number}-{_safe(name)}"
        (self.project / path).write_bytes(data)
        return path

    def is_ours(self, path: str) -> bool:
        """True for a file `save` made: right in this change's folder, and still there."""
        folder, _, name = path.rpartition("/")
        if folder != self.relative_folder or name in ("", ".", ".."):
            return False
        return (self.project / path).is_file()


def _safe(name: str) -> str:
    """A name the disk and a prompt both take: "Screen Shot 1.png" -> "Screen-Shot-1.png"; "" or "../" -> "file"."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]  # a browser may send "C:\\fakepath\\shot.png"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-.")
    return cleaned[:80] or "file"
