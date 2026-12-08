"""Small helpers the tests share: build a project folder, write a review, scan the layers.

Tests import them with `from helpers import ...` (pytest puts tests/ on the import path, next to conftest.py).
"""

import ast
import asyncio
import json
import queue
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


def review_json(steps: list[dict] | None = None, tests: list[dict] | None = None, **fields: object) -> str:
    """The text of a small valid review.json. Any field can be changed: review_json(title="Other")."""
    review: dict[str, object] = {
        "change": "004",
        "title": "Find a Maven project's tests",
        "steps": steps if steps is not None else [step()],
        "tests": tests if tests is not None else [],
    }
    review.update(fields)
    return json.dumps(review, indent=2)


def step(**fields: object) -> dict[str, object]:
    """One valid step for a review.json; change any field: step(id="init", file="src/app/__init__.py")."""
    one: dict[str, object] = {
        "id": "base",
        "file": "src/app/base.py",
        "kind": "new",
        "title": "TestCase and Adapter",
        "purpose": "One shape for a test we found.",
        "how": "TestCase is a frozen dataclass.",
    }
    one.update(fields)
    return one


def entry(**fields: object) -> dict[str, object]:
    """One valid test entry for a review.json."""
    one: dict[str, object] = {"name": "test_a", "file": "tests/test_x.py", "checks": "it works"}
    one.update(fields)
    return one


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


# The real `change-review` command, run in a project folder (M2 open, M7 status / check / schema / init).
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
