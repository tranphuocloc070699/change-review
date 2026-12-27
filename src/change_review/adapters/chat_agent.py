"""The chat's agent (PLAN M8, M34): one `ChatAgent` that starts the kind change-review.toml [chat] names.

`kind = "command"` is here: it runs a plain command (`agy -p "<prompt>"`) and gives its output in pieces as they come,
not a line at a time, so an agent that prints half a line is seen at once (M34). `acp` and `api` are in their own
files. `stop()` (M29) ends any of them from another thread, at once.

Those two load the AI providers' own packages, which takes seconds, so they are imported at the first message that
needs them (M40): `check` and `open` start without them.
"""

import codecs
import os
import subprocess
import threading
from pathlib import Path

from change_review.adapters.agent_queue import QueuedOutput
from change_review.core.agents import AgentSetup
from change_review.core.errors import ActionRefused

PLACEHOLDER = "{prompt}"
READ_SIZE = 4096  # bytes per read: whatever the agent printed so far, up to this


class AnyChatAgent:
    """The real `ChatAgent`: picks the adapter by `setup.kind`."""

    def __init__(self) -> None:
        self.command = SubprocessChatAgent()

    def start(self, setup: AgentSetup, folder: Path, prompt: str, timeout: int) -> QueuedOutput:
        if setup.kind == "acp":
            from change_review.adapters.acp_agent import AcpChatAgent

            return AcpChatAgent().start(setup, folder, prompt, timeout)
        if setup.kind == "api":
            from change_review.adapters.api_agent import ApiChatAgent

            return ApiChatAgent().start(setup, folder, prompt, timeout)
        return self.command.start(setup, folder, prompt, timeout)


class SubprocessChatAgent:
    """`kind = "command"`: a child process in the project folder, so a CLI agent reads the files itself."""

    def start(self, setup: AgentSetup, folder: Path, prompt: str, timeout: int) -> QueuedOutput:
        """Steps:
        1. Put the prompt in place of `{prompt}`; no placeholder -> it goes to stdin.
        2. Start the process now, so "not found" is a refusal before any answer streams.
        3. Read its output in its own thread, piece by piece, until it ends, Stop, or the timeout.
        """
        # step 1
        command = setup.command
        argv: list[str] = []
        for part in command:
            argv.append(part.replace(PLACEHOLDER, prompt))
        to_stdin = argv == command  # nothing was replaced
        # step 2
        try:
            process = subprocess.Popen(
                argv,
                cwd=folder,
                stdin=subprocess.PIPE if to_stdin else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
        except FileNotFoundError as error:
            raise ActionRefused(
                f"{command[0]} not found. Install it, or pick another agent in Chat settings (the gear in the chat)."
            ) from error
        if to_stdin:
            threading.Thread(target=_write_prompt, args=[process, prompt], daemon=True).start()
        # step 3
        output = QueuedOutput(timeout, process.kill)  # kill is safe after the end: Popen skips an ended process
        threading.Thread(target=_pump, args=[process, output], daemon=True).start()
        return output


def _write_prompt(process: subprocess.Popen[bytes], prompt: str) -> None:
    """In its own thread: a long prompt could fill the pipe while the agent is still writing its own output."""
    assert process.stdin is not None
    try:
        process.stdin.write(prompt.encode("utf-8"))
        process.stdin.close()
    except BrokenPipeError:
        pass  # the agent ended without reading it


def _pump(process: subprocess.Popen[bytes], output: QueuedOutput) -> None:
    """Pass on whatever the agent printed, as soon as it prints it: `os.read` returns what is there, without waiting
    for a newline. A letter cut between two reads waits for its other bytes (the incremental decoder)."""
    assert process.stdout is not None
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    descriptor = process.stdout.fileno()
    while True:
        data = os.read(descriptor, READ_SIZE)
        if data == b"":
            break
        output.put(decoder.decode(data))
    output.put(decoder.decode(b"", final=True))
    process.wait()
    output.end()
