"""How the page helps install a missing test tool (M36): one table, a row per tool, with the command typed in the
page's terminal and the folder the tool lands in. Pure: which tools are there is asked by actions/test_setups.py.

The commands are fixed text (PLAN 2.7): nothing from the project or the request goes into them, except the folder a
project's setup runs in, which is quoted for the shell (`shlex.quote`). Used by actions/run_tests.py.
"""

import shlex
from dataclasses import dataclass

from change_review.core.run_summary import InstallOffer


@dataclass(frozen=True)
class InstallRow:
    command: str  # "brew install go": typed in the terminal
    folder: str  # "/opt/homebrew/bin": where the tool lands, for the dialog
    needs: str | None = None  # "brew": a tool that must be there first; None = nothing
    changes: str | None = None  # "This adds pytest to pyproject.toml and uv.lock.": it edits the project


# The tool Run tests needs -> how to get it. A tool with no row keeps M33's link only.
INSTALLS: dict[str, InstallRow] = {
    "cargo": InstallRow("curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh", "~/.cargo/bin"),
    "npm": InstallRow("brew install node", "/opt/homebrew/bin", "brew"),
    "go": InstallRow("brew install go", "/opt/homebrew/bin", "brew"),
    "mvn": InstallRow("brew install maven", "/opt/homebrew/bin", "brew"),
    "gradle": InstallRow("brew install gradle", "/opt/homebrew/bin", "brew"),
    "just": InstallRow("brew install just", "/opt/homebrew/bin", "brew"),
    "dotnet": InstallRow("brew install --cask dotnet-sdk", "/usr/local/bin", "brew"),
    "flutter": InstallRow("brew install --cask flutter", "/opt/homebrew/bin", "brew"),
    "bun": InstallRow("curl -fsSL https://bun.sh/install | bash", "~/.bun/bin"),
    "pnpm": InstallRow("corepack enable pnpm", "next to node", "corepack"),
    "yarn": InstallRow("corepack enable yarn", "next to node", "corepack"),
    "swift": InstallRow("xcode-select --install", "/usr/bin (Apple's window opens)"),
    "pytest": InstallRow(
        "uv add --dev pytest",
        ".venv/bin",
        "uv",
        "This adds pytest to pyproject.toml and uv.lock, in the review's diff.",
    ),
    "vendor/bin/phpunit": InstallRow(
        "composer install", "vendor/bin", "composer", "This writes vendor/ and composer.lock in the project."
    ),
}

# Nothing found (no setup at all): what to set up for a language seen in the project. Rust, Go and Swift have tests
# built in, so for them it is the tool's own row, only when the tool is missing.
SETUPS: dict[str, InstallRow] = {
    "pytest": InstallRow(
        "uv init --bare && uv add --dev pytest",
        ".venv/bin",
        "uv",
        "This adds pyproject.toml and uv.lock with pytest, in the review's diff.",
    ),
    "vitest": InstallRow(
        "npm install -D vitest && npm pkg set scripts.test='vitest run'",
        "node_modules/.bin",
        "npm",
        "This adds vitest and a test script to package.json, in the review's diff.",
    ),
}
SETUP_FOR: dict[str, str] = {
    ".py": "pytest",
    ".js": "vitest",
    ".jsx": "vitest",
    ".ts": "vitest",
    ".tsx": "vitest",
    ".rs": "cargo",
    ".go": "go",
    ".swift": "swift",
}

# A tool a row needs first -> its name and install page, for "Homebrew is needed first: https://brew.sh".
NEEDS: dict[str, tuple[str, str]] = {
    "brew": ("Homebrew", "https://brew.sh"),
    "uv": ("uv", "https://docs.astral.sh/uv/getting-started/installation/"),
    "npm": ("Node.js", "https://nodejs.org/en/download"),
    "corepack": ("Node.js", "https://nodejs.org/en/download"),
    "composer": ("Composer", "https://getcomposer.org/download/"),
}

# Where installers put tools, besides PATH: the running server's PATH doesn't get a folder added after it started.
TOOL_FOLDERS = ("~/.cargo/bin", "~/.bun/bin", "/opt/homebrew/bin", "/usr/local/bin")


def install_offer(tool: str, present: set[str], folder: str) -> InstallOffer | None:
    """The `Install <tool>` button for a missing tool: `install_offer("cargo", {"brew"}, "/p")` -> the rustup command.
    None when the table has no row. `present`: the tools found on this computer; `folder`: where the setup runs."""
    row = INSTALLS.get(tool)
    if row is None:
        return None
    return _offer(tool, f"Install {tool}", row, present, folder)


def setup_offers(suffixes: set[str], present: set[str], folder: str) -> list[InstallOffer]:
    """Nothing found: one button per language seen ({".py"} -> `Set up pytest`). A built-in one (Rust, Go, Swift)
    only when its tool is missing (`Install cargo`)."""
    offers: list[InstallOffer] = []
    done: set[str] = set()
    for suffix, tool in SETUP_FOR.items():
        if suffix not in suffixes or tool in done:
            continue
        done.add(tool)
        row = SETUPS.get(tool)
        if row is not None:
            offers.append(_offer(tool, f"Set up {tool}", row, present, folder))
        elif tool not in present:
            offer = install_offer(tool, present, folder)
            if offer is not None:
                offers.append(offer)
    return offers


def needs_line(tool: str) -> str:
    """`needs_line("brew")` -> "Homebrew is needed first: https://brew.sh"."""
    name, link = NEEDS.get(tool, (tool, ""))
    return f"{name} is needed first: {link}".strip()


def _offer(tool: str, label: str, row: InstallRow, present: set[str], folder: str) -> InstallOffer:
    """Steps:
    1. The tool it needs first is missing -> no command, the line that says where to get it.
    2. It edits the project -> it runs in the setup's folder, in a subshell, so your terminal stays where it was:
       "(cd '/p/web' && npm install -D vitest ...)".
    """
    # step 1
    if row.needs is not None and row.needs not in present:
        return InstallOffer(
            tool=tool, label=label, command=None, folder=row.folder, changes=row.changes, needs=needs_line(row.needs)
        )
    # step 2
    command = row.command
    if row.changes is not None:
        command = f"(cd {shlex.quote(folder)} && {row.command})"
    return InstallOffer(tool=tool, label=label, command=command, folder=row.folder, changes=row.changes, needs=None)
