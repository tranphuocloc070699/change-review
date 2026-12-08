"""Fixtures for every test: a fresh copy of the sample project, a ReviewStore on it, and an API client."""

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

from change_review.actions.review_context import open_review
from change_review.adapters.review_store import ReviewStore
from change_review.api.app import create_app
from change_review.api.deps import AppDeps
from change_review.api.routes.page import WEB_DIST
from change_review.settings import load_settings
from helpers import TOKEN

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A copy of tests/fixtures/sample_project with change 004, ready to change.

    Steps:
    1. Copy the folder into tmp_path.
    2. Put real paths in its change-review.toml (this Python, fake_tests.py, fake_agent.py and fake_terminal.py).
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
    return copy


@pytest.fixture
def store(project: Path) -> ReviewStore:
    return ReviewStore(project, load_settings(project))


@pytest.fixture
def client(project: Path) -> TestClient:
    """The app of `change-review open 004` on the sample project, without a real server. Not logged in yet.

    The base URL is 127.0.0.1, not TestClient's "testserver": the host check lets only 127.0.0.1 and localhost in.
    """
    context = open_review(project, "004")
    app = create_app(AppDeps(context=context, token=TOKEN))
    return TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture
def live_server(project: Path) -> Iterator[str]:
    """A real server on the sample project, for the browser tests. Yields the link with the token, like the CLI prints.

    Steps:
    1. The browser needs the built page: stop with a clear message if it is missing.
    2. Listen on a free port of 127.0.0.1 and start uvicorn in a thread (its own event loop, so the watcher runs).
    3. Wait until it serves, yield the link, then stop it.
    """
    # step 1
    if not (WEB_DIST / "index.html").is_file():
        pytest.fail("The page is not built: run `just web-build` first.")
    # step 2
    context = open_review(project, "004")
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
