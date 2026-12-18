"""A fake CLI agent that speaks ACP over stdio (M34). Never calls a real AI (PLAN 4.3).

The prompt's last line picks what to do, as in fake_agent.py:

`hello` -> the answer in two pieces, "Hel" then "lo", 0.2 s apart.
`quiet` -> 30 s with no output, like an agent that thinks; `quiet` in `.change-review/fake-notes` does the same for
the notes prompt (A34.6: Stop must end it at once).
`edit` -> asks for permission first; the answer says which option the page's server picked.
Anything else -> "fake acp agent: <the last line>".
"""

import asyncio
from pathlib import Path
from typing import Any

from acp import PROTOCOL_VERSION, Client, run_agent
from acp.schema import (
    AgentMessageChunk,
    InitializeResponse,
    NewSessionResponse,
    PermissionOption,
    PromptResponse,
    TextContentBlock,
    ToolCallUpdate,
)


class FakeAgent:
    def __init__(self) -> None:
        self.client: Client | None = None

    def on_connect(self, conn: Client) -> None:
        self.client = conn

    async def initialize(self, protocol_version: int, **kwargs: Any) -> InitializeResponse:
        return InitializeResponse(protocol_version=PROTOCOL_VERSION)

    async def new_session(self, cwd: str, **kwargs: Any) -> NewSessionResponse:
        return NewSessionResponse(session_id="fake-session")

    async def cancel(self, session_id: str, **kwargs: Any) -> None:
        return None

    async def prompt(self, session_id: str, prompt: list[Any], **kwargs: Any) -> PromptResponse:
        text = ""
        for block in prompt:
            text += getattr(block, "text", "")
        lines = [line for line in text.splitlines() if line.strip()]
        message = lines[-1].strip() if lines else ""
        mode_file = Path(".change-review/fake-notes")
        notes_mode = mode_file.read_text().strip() if mode_file.is_file() else ""
        if message == "quiet" or (message == "Print only the JSON." and notes_mode == "quiet"):
            await asyncio.sleep(30)
        elif message == "hello":
            await self.say(session_id, "Hel")
            await asyncio.sleep(0.2)
            await self.say(session_id, "lo")
        elif message == "edit":
            await self.ask(session_id)
        else:
            await self.say(session_id, f"fake acp agent: {message}")
        return PromptResponse(stop_reason="end_turn")

    async def say(self, session_id: str, text: str) -> None:
        assert self.client is not None
        await self.client.session_update(
            session_id=session_id, update=AgentMessageChunk(content=TextContentBlock(text=text))
        )

    async def ask(self, session_id: str) -> None:
        assert self.client is not None
        options = [
            PermissionOption(option_id="no", name="Reject", kind="reject_once"),
            PermissionOption(option_id="yes", name="Allow", kind="allow_once"),
        ]
        tool_call = ToolCallUpdate(tool_call_id="edit-1", title="Edit src/app/maven.py")
        answer = await self.client.request_permission(session_id=session_id, tool_call=tool_call, options=options)
        picked = getattr(answer.outcome, "option_id", "cancelled")
        await self.say(session_id, f"permission: {picked}")


asyncio.run(run_agent(FakeAgent()))  # type: ignore[arg-type]
