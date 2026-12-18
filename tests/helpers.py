"""Small helpers the tests share: build a project folder, write a review, scan the layers.

Tests import them with `from helpers import ...` (pytest puts tests/ on the import path, next to conftest.py).
"""

import ast
import asyncio
import json
import queue
import re
import subprocess
import sys
import threading
from collections.abc import Coroutine
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

NOTES = "docs/project-files/changes"


def make_project(tmp_path: Path, files: dict[str, str]) -> Path:
    """Make a project folder under tmp_path with these files and return it.

    `files` maps a path inside the project to its text: {"docs/project-files/changes/004-a.review.json": "{...}"}.
    """
    project = tmp_path / "project"
    project.mkdir()
    for relative_path, text in files.items():
        path = project / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return project


def review_json(**fields: object) -> str:
    """A small valid review.json (M27: title, questions, line notes); change a field: review_json(title="X")."""
    review: dict[str, object] = {"change": "004", "title": "Find a Maven project's tests"}
    review.update(fields)
    return json.dumps(review, indent=2)


def git(project: Path, *args: str) -> str:
    """Run git in the project and give its output; a failure fails the test with git's message."""
    done = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout


def commit_all(project: Path, message: str) -> str:
    """Make the folder a git repo if it isn't one, commit every file in it, and return the commit id."""
    if not (project / ".git").exists():
        git(project, "init", "--quiet", "--initial-branch=main")
        git(project, "config", "user.email", "test@example.com")
        git(project, "config", "user.name", "Test")
        git(project, "config", "commit.gpgsign", "false")
    git(project, "add", "--all")
    git(project, "commit", "--quiet", "--allow-empty", "-m", message)
    return git(project, "rev-parse", "HEAD").strip()


def write_tree(source: Path, target: Path) -> None:
    """Copy every file under `source` into `target`, at the same paths, over what is there."""
    for path in sorted(source.rglob("*")):
        if path.is_file():
            copy = target / path.relative_to(source)
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(path.read_bytes())


# Which layer each layer may import from (PLAN 2.1). "settings" is config read at the edge: anyone but core may use it.
ALLOWED = {
    "core": {"core"},
    "adapters": {"core", "adapters", "settings"},
    "actions": {"core", "adapters", "actions", "settings"},
    "api": {"core", "actions", "api", "settings"},
    "cli": {"core", "actions", "server", "settings"},
    "server": {"core", "actions", "api", "settings"},
    "settings": {"core"},
    "__main__": {"cli"},
    "__init__": set(),
}
# Outside modules core must not import: core stays pure (no web, no processes, no disk).
CORE_BANNED = {"fastapi", "starlette", "uvicorn", "subprocess", "asyncio", "os", "shutil", "watchfiles", "tomllib"}


def layer_breaks(package: Path) -> list[str]:
    """Every import in the package that breaks the layer rules, as readable lines.

    Steps:
    1. For each .py file, find its layer from its path ("core/status.py" -> "core").
    2. Read its imports with ast (the code is not run).
    3. Report an import of ours from a layer it may not use, and a banned module in core.
    """
    breaks = []
    for path in sorted(package.rglob("*.py")):
        # step 1
        relative = path.relative_to(package)  # "core/status.py"
        layer = _layer_of(relative.parts)  # "core"
        # step 2
        tree = ast.parse(path.read_text())
        for imported in _imports(tree):
            # step 3
            breaks.extend(_check(relative, layer, imported, package.name))
    return breaks


def _layer_of(parts: tuple[str, ...]) -> str:
    if len(parts) > 1:
        return parts[0]  # ("core", "status.py") -> "core"
    return parts[0].removesuffix(".py")  # ("cli.py",) -> "cli"


def _imports(tree: ast.Module) -> list[str]:
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.append(alias.name)  # "change_review.core.status"
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            names.append(node.module)
    return names


def _check(relative: Path, layer: str, imported: str, package_name: str) -> list[str]:
    parts = imported.split(".")  # ["change_review", "adapters", "review_store"]
    if layer == "core" and parts[0] in CORE_BANNED:
        return [f"{relative}: core imports {imported}"]
    if parts[0] != package_name or len(parts) == 1:
        return []  # not ours, or the package root (`from change_review import __version__`)
    target = parts[1]  # "adapters"
    if target in ALLOWED.get(layer, set()):
        return []
    return [f"{relative}: {layer} imports {imported}"]


# The token the `client` fixture's app expects. The real CLI makes a random one per run.
TOKEN = "test-token"


def login(client: TestClient) -> None:
    """Do what the browser does with the link the CLI prints: GET /?token=..., keep the cookie it sets."""
    response = client.get(f"/?token={TOKEN}", follow_redirects=False)
    assert response.status_code == 303, response.text


def run_async[T](coroutine: Coroutine[Any, Any, T]) -> T:
    """asyncio.run in a fresh thread. Playwright's sync API keeps an event loop on the main thread after a browser test,
    and asyncio.run refuses to start inside a running loop."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coroutine).result()


# The real `change-review` command, run in a project folder (open, commit, branch, check, schema, init, off).
def run_cli(project: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "change_review", *args],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=10,
    )


def first_line(process: subprocess.Popen[str], timeout: float) -> str:
    """The first stdout line of a running process, or fail after `timeout` seconds (readline alone could hang)."""
    lines: queue.Queue[str] = queue.Queue()
    reader = threading.Thread(target=_put_first_line, args=(process, lines), daemon=True)
    reader.start()
    try:
        return lines.get(timeout=timeout)
    except queue.Empty:
        pytest.fail(f"no URL line within {timeout} s")


def _put_first_line(process: subprocess.Popen[str], lines: queue.Queue[str]) -> None:
    assert process.stdout is not None
    lines.put(process.stdout.readline())


# Round 7: watch the page frame by frame while something happens, to catch a scrollbar that flashes or a jump.
_WATCH_JS = """(selectors) => {
  const name = (el) => el.getAttribute('aria-label') || el.className.toString().split(' ')[0] || el.tagName;
  const frames = [];
  window.__frames = frames;
  function look() {
    const overflowing = [];
    for (const el of document.querySelectorAll('*')) {
      const style = getComputedStyle(el);
      const y = /(auto|scroll)/.test(style.overflowY) && el.scrollHeight > el.clientHeight + 1;
      const x = /(auto|scroll)/.test(style.overflowX) && el.scrollWidth > el.clientWidth + 1;
      if (x || y) overflowing.push(name(el) + (y ? ' (y)' : ' (x)'));
    }
    const root = document.scrollingElement; // the window's own scrollbars: its overflow is "visible", not "auto"
    if (root.scrollHeight > root.clientHeight + 1) overflowing.push('window (y)');
    if (root.scrollWidth > root.clientWidth + 1) overflowing.push('window (x)');
    const found = selectors.map((s) => document.querySelector(s));
    const tops = found.map((el) => el?.getBoundingClientRect().top ?? null);
    const opacities = found.map((el) => (el ? Number(getComputedStyle(el).opacity) : null));
    frames.push({ overflowing, tops, opacities });
    if (window.__frames === frames) requestAnimationFrame(look);
  }
  requestAnimationFrame(look);
}"""


def watch_frames(page: Any, action: Any, selectors: list[str] | None = None, ms: int = 700) -> list[dict[str, Any]]:
    """Run `action()` and record each drawn frame for `ms`: which scroll boxes overflow, and the top edge (px) of each
    CSS selector in `selectors` and its opacity. Returns
    [{"overflowing": ["Questions (y)"], "tops": [212.0], "opacities": [1.0]}, ...]."""
    page.evaluate(_WATCH_JS, selectors or [])
    action()
    page.wait_for_timeout(ms)
    return page.evaluate("() => { const f = window.__frames; window.__frames = null; return f; }")


def scrollbar_flashes(frames: list[dict[str, Any]]) -> list[str]:
    """Scroll boxes whose scrollbar came and went: missing in a frame, there in a later one, missing again after."""
    boxes = {box for frame in frames for box in frame["overflowing"]}
    flashes = []
    for box in boxes:
        seen = "".join("1" if box in frame["overflowing"] else "0" for frame in frames)  # "0011100"
        if re.search("01+0", seen):
            flashes.append(box)
    return sorted(flashes)


# The after side of a diff box: the text of every row that is not "-" (the last cell of a row is its code).
_AFTER_SIDE_JS = """(box) => {
  const lines = [];
  for (const row of box.querySelectorAll("[data-sign]")) {
    if (row.dataset.sign !== "-") lines.push(row.lastElementChild.textContent);
  }
  return lines;
}"""


def after_side_lines(code: Any) -> list[str]:
    """The lines of the file after the change that a "Code" group (DiffLines: file view, file card) shows, in order.

    A new file gives every line; a changed one gives the " " and "+" rows: ["from app.maven import MavenAdapter", ...].
    Waits for the first row first (the rows come with the file's answer).
    """
    code.locator("[data-sign]").first.wait_for()
    return code.evaluate(_AFTER_SIDE_JS)
