"""Fixtures for every test: a fresh git repo of the sample project with change 004 on disk, and an API client."""

import shutil
import socket
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from change_review.actions import test_setups
from change_review.actions.review_context import ReviewContext
from change_review.actions.sources import open_commit, open_work
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from change_review.api.routes.page import WEB_DIST
from helpers import NOTES, TOKEN, commit_all, review_json, write_tree

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def no_install_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run tests looks for a tool in the folders installers use (M36: `~/.cargo/bin`, `/opt/homebrew/bin`). In the
    tests that is one empty folder of tmp_path, so a tool on this computer never counts. Returns it."""
    folder = tmp_path / "tools"
    monkeypatch.setattr(test_setups, "TOOL_FOLDERS", (str(folder),))
    return folder


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A git repo of tests/fixtures/sample_project, with change 004 (tests/fixtures/sample_change) written on top and
    not committed: what an agent leaves behind (M27).

    Steps:
    1. Copy the folder into tmp_path.
    2. Put real paths in its change-review.toml (this Python, fake_tests.py, fake_agent.py and fake_terminal.py).
    3. Make it a repo and commit it: that is the base, HEAD.
    4. Write the change's files over it.
    """
    # step 1
    copy = tmp_path / "project"
    shutil.copytree(FIXTURES / "sample_project", copy)
    # step 2
    toml = copy / "change-review.toml"
    text = toml.read_text()
    text = text.replace("PYTHON", sys.executable)
    text = text.replace("FAKE_TESTS", str(FIXTURES / "fake_tests.py"))
    text = text.replace("FAKE_AGENT", str(FIXTURES / "fake_agent.py"))
    text = text.replace("FAKE_TERMINAL", str(FIXTURES / "fake_terminal.py"))
    toml.write_text(text)
    # step 3
    commit_all(copy, "base")
    # step 4
    write_tree(FIXTURES / "sample_change", copy)
    return copy


@pytest.fixture
def client(project: Path) -> TestClient:
    """The app of `change-review open` on the sample project, without a real server. Not logged in yet.

    The base URL is 127.0.0.1, not TestClient's "testserver": the host check lets only 127.0.0.1 and localhost in.
    """
    context = open_work(project).context
    app = create_app(AppDeps(context=context, token=TOKEN))
    return TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture
def live_server(project: Path) -> Iterator[str]:
    """A real server on the sample project, for the browser tests. Yields the link with its token."""
    yield from _serve(open_work(project).context)


@pytest.fixture
def commit_server(project: Path) -> Iterator[str]:
    """Like `live_server`, on one commit that holds two reviews: 004 and 005 "Add later" (M40)."""
    (project / NOTES / "005-later.review.json").write_text(review_json(change="005", title="Add later"))
    commit_all(project, "Two changes")
    yield from _serve(open_commit(project, "HEAD").context)


def _serve(context: ReviewContext) -> Iterator[str]:
    """Steps:
    1. The browser needs the built page: stop with a clear message if it is missing.
    2. Listen on a free port of 127.0.0.1 and start uvicorn in a thread (its own event loop, so the watcher runs).
    3. Wait until it serves, yield the link, then stop it.
    """
    # step 1
    if not (WEB_DIST / "index.html").is_file():
        pytest.fail("The page is not built: run `just web-build` first.")
    # step 2
    app = create_app(AppDeps(context=context, token=TOKEN))
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))  # port 0: the OS picks a free one
    sock.listen()
    port = sock.getsockname()[1]  # 53122
    # An open event stream would hold the shutdown; give it 1 s, then cut it.
    config = uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=1)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    # step 3
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline:
            pytest.fail("The live server did not start within 10 s.")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/?token={TOKEN}"
    server.should_exit = True
    thread.join(timeout=10)
    sock.close()
