"""How Run tests finds the test command when change-review.toml has none (M33).

It runs M20's rules (`core/test_command.detect_test_command`) on the after side's top folder, then on each folder one
level down (`src-tauri/`, `web/`). Two or more found: the page asks which one, and the pick is kept in
`.change-review/test-setup` (the folder: "src-tauri"), so the next run takes it. Used by actions/run_tests.py.
"""

import shutil
from pathlib import Path

from change_review.adapters.git_repo import ignore_state
from change_review.core.run_summary import TestSetup
from change_review.core.test_command import DETECT_READS, FoundCommand, detect_test_command
from change_review.core.tool_install import NEEDS, SETUP_FOR, TOOL_FOLDERS

PICKED = Path(".change-review") / "test-setup"  # from the project: the folder of the setup you picked
# Folders one level down that never hold a setup of their own: tools' and builds' folders.
SKIPPED = {"node_modules", "target", "dist", "build", "vendor", "venv", "__pycache__", "docs"}
SCAN_DEPTH = 2  # how deep `suffixes_seen` looks for a language's files: the top and two levels down


def find_setups(top: Path) -> list[TestSetup]:
    """The setups under `top`, the top's first: [TestSetup(".", ["npm", "test"]), TestSetup("src-tauri", ...)].

    Steps:
    1. The top folder: the first rule that matches.
    2. Each folder one level down (not hidden, not a tool's folder), in name order: the same.
    """
    setups: list[TestSetup] = []
    # step 1
    found = detect_in(top)
    if found is not None:
        setups.append(TestSetup(folder=".", command=found.command, because=found.because))
    # step 2
    for child in sorted(top.iterdir()):
        if not child.is_dir() or child.name.startswith(".") or child.name in SKIPPED:
            continue
        found = detect_in(child)
        if found is not None:
            setups.append(TestSetup(folder=child.name, command=found.command, because=f"{child.name}/{found.because}"))
    return setups


def detect_in(folder: Path) -> FoundCommand | None:
    """M20's rules on the files at the top of one folder: pom.xml -> ./mvnw test. Also what `init` writes."""
    names = {child.name for child in folder.iterdir()}  # {"pom.xml", "src"}
    texts: dict[str, str] = {}
    for name in DETECT_READS:
        path = folder / name
        if path.is_file():
            texts[name] = path.read_text(encoding="utf-8", errors="replace")
    return detect_test_command(names, texts)


def picked_folder(project: Path) -> str | None:
    """The folder of the setup picked last time: "src-tauri"; None before the first pick."""
    file = project / PICKED
    if not file.is_file():
        return None
    return file.read_text(encoding="utf-8").strip() or None


def keep_pick(project: Path, folder: str) -> None:
    """Remember the setup you picked, in `.change-review/` (never committed: its .gitignore has `*`)."""
    ignore_state(project)
    (project / PICKED).write_text(folder + "\n", encoding="utf-8")


def find_tool(tool: str, folder: Path) -> str | None:
    """Where `tool` is: "/Users/me/.cargo/bin/cargo"; None when nowhere.

    Steps:
    1. A path ("./mvnw", "vendor/bin/phpunit"): in `folder`.
    2. A name ("cargo"): on PATH.
    3. Else in the setup's own `.venv/bin` (pytest after `uv add`), then in the folders installers use (M36:
       `~/.cargo/bin`), which the running server's PATH doesn't have when the tool came after it started.
    """
    # step 1
    if "/" in tool:
        return tool if (folder / tool).is_file() or Path(tool).is_file() else None
    # step 2
    on_path = shutil.which(tool)
    if on_path is not None:
        return tool
    # step 3
    for place in [folder / ".venv" / "bin", *tool_folders()]:
        found = shutil.which(tool, path=str(place))
        if found is not None:
            return found
    return None


def tool_folders() -> list[Path]:
    """TOOL_FOLDERS with `~` made the home folder: [Path("/Users/me/.cargo/bin"), Path("/opt/homebrew/bin"), ...]."""
    return [Path(place).expanduser() for place in TOOL_FOLDERS]


def present_tools(folder: Path) -> set[str]:
    """The tools an install row may need, and the built-in test tools, that are here: {"brew", "uv", "cargo"}."""
    present: set[str] = set()
    for tool in [*NEEDS, *SETUP_FOR.values()]:
        if find_tool(tool, folder) is not None:
            present.add(tool)
    return present


def suffixes_seen(top: Path) -> set[str]:
    """The file suffixes under `top`, two levels deep, hidden and tools' folders left out: {".py", ".md"}."""
    seen: set[str] = set()
    folders = [(top, 0)]
    while folders:
        folder, depth = folders.pop()
        for child in folder.iterdir():
            if child.name.startswith(".") or child.name in SKIPPED:
                continue
            if child.is_file():
                seen.add(child.suffix.lower())
            elif child.is_dir() and depth < SCAN_DEPTH:
                folders.append((child, depth + 1))
    return seen
