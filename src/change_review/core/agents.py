"""The agents the chat knows (M34): how to start each one, and what must be on this computer for it to work.

Three kinds behind one port (`ChatAgent`): `acp`, a CLI agent that speaks the Agent Client Protocol over stdio;
`api`, a model reached with a key; `command`, a plain command whose output is the answer. The table is made from the
ACP registry (2026-12-15). `actions/chat_settings.py` checks which ones are found; the gear menu lists them.
"""

from dataclasses import dataclass
from typing import Literal

AgentKind = Literal["acp", "api", "command"]


@dataclass(frozen=True)
class AgentSetup:
    """What the chat starts: the gear menu's choice, read from change-review.toml [chat]."""

    kind: AgentKind  # "acp"
    command: list[str]  # ["gemini", "--acp"]; `command` kind: {prompt} is replaced; `api`: unused
    model: str | None = None  # `api`: "anthropic:claude-sonnet-5-5" (provider:model)
    base_url: str | None = None  # `api`: another server for the provider, "http://localhost:11434"


@dataclass(frozen=True)
class KnownAgent:
    name: str  # "gemini": saved as [chat] agent
    label: str  # "Gemini CLI"
    setup: AgentSetup
    needs: tuple[str, ...]  # programs that must be on PATH: ("claude", "npx")
    key: str | None = None  # `api`: the environment variable with the key, "ANTHROPIC_API_KEY"


# The ACP adapters for Claude Code and Codex run with npx: they need Node besides the agent itself.
CLAUDE_ACP = ["npx", "-y", "@agentclientprotocol/claude-agent-acp"]
CODEX_ACP = ["npx", "-y", "@agentclientprotocol/codex-acp"]

AGENTS: tuple[KnownAgent, ...] = (
    KnownAgent("claude", "Claude Code", AgentSetup("acp", CLAUDE_ACP), ("claude", "npx")),
    KnownAgent("codex", "Codex", AgentSetup("acp", CODEX_ACP), ("codex", "npx")),
    KnownAgent("gemini", "Gemini CLI", AgentSetup("acp", ["gemini", "--acp"]), ("gemini",)),
    KnownAgent("opencode", "OpenCode", AgentSetup("acp", ["opencode", "acp"]), ("opencode",)),
    KnownAgent("goose", "Goose", AgentSetup("acp", ["goose", "acp"]), ("goose",)),
    KnownAgent("copilot", "GitHub Copilot CLI", AgentSetup("acp", ["copilot", "--acp"]), ("copilot",)),
    KnownAgent(
        "agy", "Antigravity", AgentSetup("command", ["agy", "--mode", "accept-edits", "-p", "{prompt}"]), ("agy",)
    ),
    KnownAgent(
        "anthropic-api",
        "Anthropic API",
        AgentSetup("api", [], "anthropic:claude-sonnet-5-5"),
        (),
        "ANTHROPIC_API_KEY",
    ),
    KnownAgent("openai-api", "OpenAI API", AgentSetup("api", [], "openai:gpt-5"), (), "OPENAI_API_KEY"),
    KnownAgent("gemini-api", "Gemini API", AgentSetup("api", [], "gemini:gemini-2.5-flash"), (), "GEMINI_API_KEY"),
    KnownAgent("ollama", "Ollama (local)", AgentSetup("api", [], "ollama:llama3.2"), ("ollama",)),
)

# The key each API provider reads ("anthropic:claude-…" -> ANTHROPIC_API_KEY). None: a local model, no key.
API_KEYS: dict[str, str | None] = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "ollama": None,
}


def key_for(model: str) -> str | None:
    """The environment variable that holds the key of `model`'s provider: "openai:gpt-5" -> "OPENAI_API_KEY".

    A provider this table doesn't know: "<PROVIDER>_API_KEY", the name `any-llm` reads for most of them.
    """
    provider = model.split(":", 1)[0]  # "openai"
    if provider in API_KEYS:
        return API_KEYS[provider]
    return f"{provider.upper()}_API_KEY"
