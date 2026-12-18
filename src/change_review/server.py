"""Start the server for one review: pick the port, make the token, print the link, open the browser, serve.

Used by `change-review open`, `commit` and `branch` (cli.py). `dev_app` is for `just dev` only (a known token,
auto-reload).
"""

import contextlib
import os
import secrets
import socket
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from change_review.actions.review_context import ReviewContext
from change_review.actions.sources import open_work
from change_review.api.app import create_app
from change_review.api.deps import AppDeps

HOST = "127.0.0.1"  # never 0.0.0.0: only programs on this computer can reach the page (PLAN 2.7)
DEFAULT_PORT = 8765


def serve(context: ReviewContext, port: int, open_browser: bool) -> int:
    """Serve the review page until Ctrl+C. Returns the exit code.

    Steps:
    1. Make a new random token for this run.
    2. Take the port (8765), or a free one the OS picks when it is busy or when `port` is 0.
    3. Print the link, then open it in the browser.
    4. Run uvicorn on that socket.
    """
    # step 1
    token = secrets.token_urlsafe(24)  # "q3Zt0b...": 24 random bytes as 32 URL-safe characters
    app = create_app(AppDeps(context=context, token=token))
    # step 2
    sock = _listen(port)
    real_port = sock.getsockname()[1]  # 8765, or e.g. 53122 when the OS picked one
    config = uvicorn.Config(
        app, log_level="warning", timeout_graceful_shutdown=1
    )  # an open event stream: cut it at 1 s
    server = uvicorn.Server(config)
    # Ctrl+C can come at any moment, even before uvicorn takes over the signal; uvicorn also raises it again after its
    # clean shutdown. Either way it ends up here.
    with contextlib.suppress(KeyboardInterrupt):
        # step 3
        url = f"http://{HOST}:{real_port}/?token={token}"
        print(f"Review page: {url}", flush=True)
        if open_browser:
            webbrowser.open(url)
        # step 4
        server.run(sockets=[sock])
    return 0


def dev_app() -> FastAPI:
    """The app for `just dev`: the project and the token come from environment variables the justfile sets."""
    project = Path(os.environ["CHANGE_REVIEW_PROJECT"])  # ".dev/project", a git repo with uncommitted work
    context = open_work(project).context
    return create_app(AppDeps(context=context, token=os.environ["CHANGE_REVIEW_TOKEN"]))


def _listen(port: int) -> socket.socket:
    """A socket that already listens on 127.0.0.1, so the link works the moment it is printed."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # reuse a port a closed server left in TIME_WAIT
    try:
        sock.bind((HOST, port))
    except OSError:
        sock.bind((HOST, 0))  # 8765 is busy (another review is open): port 0 asks the OS for any free port
    sock.listen()
    return sock
