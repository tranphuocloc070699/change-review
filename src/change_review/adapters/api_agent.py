"""A model reached with a key (M34): Anthropic, OpenAI, Gemini, or a local Ollama, through `any-llm`, streamed.

The key is read from the environment (`ANTHROPIC_API_KEY`, …), never from change-review.toml. This agent can't read
or edit files itself: the prompt it gets is all it knows.
"""

import os
import threading
from collections.abc import Iterator
from pathlib import Path

import anthropic
import httpx
import ollama
import openai
from any_llm import AnyLLMError, completion
from any_llm.types.completion import ChatCompletionChunk
from google.genai import errors as gemini_errors

from change_review.adapters.agent_queue import QueuedOutput
from change_review.core.agents import AgentSetup, key_for
from change_review.core.errors import ActionRefused

# What a provider's own client raises (any-llm passes them on): no server, a wrong key, a model it doesn't have.
API_ERRORS = (
    AnyLLMError,
    openai.OpenAIError,
    anthropic.AnthropicError,
    gemini_errors.APIError,
    ollama.ResponseError,
    httpx.HTTPError,
    OSError,
    ValueError,
)


class ApiChatAgent:
    """Implements `ChatAgent` for `kind = "api"`."""

    def start(self, setup: AgentSetup, folder: Path, prompt: str, timeout: int) -> QueuedOutput:
        """Steps:
        1. Refuse now with no model, or with no key in the environment: the message names the variable.
        2. Ask in its own thread; each piece of text goes to the output as it comes. Stop ends the output at once;
           the thread drops the rest of the stream.
        """
        # step 1
        model = setup.model or ""
        if ":" not in model:
            raise ActionRefused(
                f"No model set (got {model!r}). In Chat settings, Advanced, write one as provider:model, "
                '"anthropic:claude-sonnet-5-5".'
            )
        key = key_for(model)  # "ANTHROPIC_API_KEY"
        if key is not None and os.environ.get(key, "") == "":
            raise ActionRefused(f"{key} is not set. Set it in the shell that runs change-review, then start it again.")
        # step 2
        stopped = threading.Event()
        output = QueuedOutput(timeout, stopped.set)
        thread = threading.Thread(target=_ask, args=[setup, model, prompt, timeout, output, stopped], daemon=True)
        thread.start()
        return output


def _ask(
    setup: AgentSetup,
    model: str,
    prompt: str,
    timeout: int,
    output: QueuedOutput,
    stopped: threading.Event,
) -> None:
    """In the agent's thread: stream the answer into `output`, until it ends or Stop."""
    try:
        stream = completion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            stream=True,
            api_base=setup.base_url,
            timeout=timeout,
        )
        if isinstance(stream, Iterator):
            for chunk in stream:
                if stopped.is_set():
                    return
                output.put(_text(chunk))
    except API_ERRORS as error:
        output.put(f"\nThe model API stopped with an error: {error}\n")
    finally:
        output.end()


def _text(chunk: ChatCompletionChunk) -> str:
    """The new text in one streamed chunk; "" when it has none (the role, or the finish reason)."""
    if not chunk.choices:
        return ""
    return chunk.choices[0].delta.content or ""
