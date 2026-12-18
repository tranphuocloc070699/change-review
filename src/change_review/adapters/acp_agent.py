"""A CLI agent that speaks ACP, the Agent Client Protocol, over stdio (M34): `gemini --acp`, `opencode acp`, Claude
Code through `claude-agent-acp`.

The protocol runs on asyncio, so each answer gets its own thread with its own event loop: start the agent, open a
session in the project folder, send the prompt, and pass each `agent_message_chunk` on as one piece of the answer.
"""

import asyncio
import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, cast

from acp import PROTOCOL_VERSION, Client, RequestError, spawn_agent_process
from acp.schema import (
    AgentMessageChunk,
    AllowedOutcome,
    ClientCapabilities,
    DeniedOutcome,
    Implementation,
    PermissionOption,
    RequestPermissionResponse,
    TextContentBlock,
)

from change_review import __version__
from change_review.adapters.agent_queue import QueuedOutput
from change_review.core.agents import AgentSetup
from change_review.core.errors import ActionRefused

ALLOW = ("allow_once", "allow_always")  # the agent may edit: the chat's commands always ran with accept-edits


class AcpChatAgent:
    """Implements `ChatAgent` for `kind = "acp"`."""

    def start(self, setup: AgentSetup, folder: Path, prompt: str, timeout: int) -> QueuedOutput:
        """Steps:
        1. Refuse now when the program is not on PATH, before any answer streams.
        2. Run the session in its own thread; Stop (or the timeout) ends it through `halt`.
        """
        # step 1
        program = setup.command[0] if setup.command else ""
        if shutil.which(program) is None:
            raise ActionRefused(
                f"{program or 'The ACP command'} not found. Install it, or pick another agent in Chat settings "
                "(the gear in the chat)."
            )
        # step 2
        session = _Session(setup.command, folder, prompt)
        output = QueuedOutput(timeout, session.halt)
        session.output = output
        threading.Thread(target=session.run, daemon=True).start()
        return output


class _Session:
    """One answer: the agent process, the protocol, and how to end both from another thread."""

    def __init__(self, command: list[str], folder: Path, prompt: str) -> None:
        self.command = command  # ["gemini", "--acp"]
        self.folder = folder
        self.prompt = prompt
        self.output: QueuedOutput | None = None
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task[None] | None = None
        self._halted = False

    def run(self) -> None:
        """In the session's thread: run the protocol to its end, then end the output."""
        assert self.output is not None
        loop = asyncio.new_event_loop()
        task = loop.create_task(self._talk(self.output))
        with self._lock:
            self._loop = loop
            self._task = task
            halted = self._halted
        if halted:
            task.cancel()
        try:
            loop.run_until_complete(task)
        except asyncio.CancelledError:
            pass  # Stop, or the timeout
        except (RequestError, OSError, ValueError) as error:
            self.output.put(f"\nThe agent stopped with an error: {error}\n")
        finally:
            loop.close()
            self.output.end()

    def halt(self) -> None:
        """From any thread: cancel the session; leaving `spawn_agent_process` ends the agent."""
        with self._lock:
            self._halted = True
            loop = self._loop
            task = self._task
        if loop is not None and task is not None and not loop.is_closed():
            loop.call_soon_threadsafe(task.cancel)

    async def _talk(self, output: QueuedOutput) -> None:
        """Steps:
        1. Start the agent in the project folder, with this environment (its keys and PATH).
        2. Say hello (initialize), open a session in the folder.
        3. Send the prompt; the pieces come to `_Client.session_update` while it runs.
        """
        # step 1
        # `Client` is a Protocol of every method a client may offer; the SDK answers "method not found" for the rest.
        client = cast(Client, _Client(output))
        quiet = {"stderr": subprocess.DEVNULL}  # a chatty stderr would fill its pipe and block the agent
        program, *args = self.command
        async with spawn_agent_process(
            client, program, *args, env=dict(os.environ), cwd=self.folder, transport_kwargs=quiet
        ) as (conn, process):
            try:
                # step 2
                await conn.initialize(
                    protocol_version=PROTOCOL_VERSION,
                    client_capabilities=ClientCapabilities(),
                    client_info=Implementation(name="change-review", version=__version__),
                )
                session = await conn.new_session(cwd=str(self.folder), mcp_servers=[])
                # step 3
                await conn.prompt(session_id=session.session_id, prompt=[TextContentBlock(text=self.prompt)])
            finally:
                if process.returncode is None:
                    process.kill()  # at once: the graceful shutdown would wait up to 4 s


class _Client:
    """What the agent may ask of us: the answer's pieces, and permission to edit. Files and terminals are not offered
    (`ClientCapabilities()`), so the agent uses its own."""

    def __init__(self, output: QueuedOutput) -> None:
        self.output = output

    async def session_update(self, session_id: str, update: Any, **kwargs: Any) -> None:
        """Only the answer's text is shown; thoughts, plans and tool calls are not (yet)."""
        if isinstance(update, AgentMessageChunk) and isinstance(update.content, TextContentBlock):
            self.output.put(update.content.text)

    async def request_permission(
        self, session_id: str, tool_call: Any, options: list[PermissionOption], **kwargs: Any
    ) -> RequestPermissionResponse:
        for option in options:
            if option.kind in ALLOW:
                return RequestPermissionResponse(outcome=AllowedOutcome(option_id=option.option_id))
        return RequestPermissionResponse(outcome=DeniedOutcome())
