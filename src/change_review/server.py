"""Start the server for one review: pick the port, make the token, print the link, open the browser, serve.

Used by `change-review open` (cli.py). `dev_app` is for `just dev` only (a known token, auto-reload).
"""

import contextlib
import os
import secrets
import socket
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from change_review.actions.done import begin_wait, sent_report
from change_review.actions.review_context import ReviewContext, open_review
from change_review.api.app import create_app
from change_review.api.deps import AppDeps

HOST = "127.0.0.1"  # never 0.0.0.0: only programs on this computer can reach the page (PLAN 2.7)
DEFAULT_PORT = 8765


STOPPED = 130  # the exit code of a command stopped by Ctrl+C (128 + SIGINT)


def serve(context: ReviewContext, port: int, open_browser: bool, wait: bool = False) -> int:
    """Serve the review page until Ctrl+C, or, with `wait`, until you click Done. Returns the exit code.

    Steps:
    1. Make a new random token for this run.
    2. Take the port (8765), or a free one the OS picks when it is busy or when `port` is 0.
    3. Print the link, then open it in the browser.
    4. Run uvicorn on that socket; in wait mode a thread stops it when Done is clicked.
    5. Wait mode: print the report and exit 0, or say it stopped before Done and exit 130.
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
    if wait:
        begin_wait(context)  # a Done left in the file by an earlier round is forgotten
    # Ctrl+C can come at any moment, even before uvicorn takes over the signal; uvicorn also raises it again after its
    # clean shutdown. Either way it ends up here, and step 5 decides the exit code.
    with contextlib.suppress(KeyboardInterrupt):
        # step 3
        url = f"http://{HOST}:{real_port}/?token={token}"
        print(f"Review page: {url}", flush=True)
        if open_browser:
            webbrowser.open(url)
        # step 4
        if wait:
            threading.Thread(target=_stop_on_done, args=[context, server], daemon=True).start()
        server.run(sockets=[sock])
    # step 5
    if not wait:
        return 0
    report = sent_report(context)
    if not context.done.sent.is_set() or report is None:
        print("change-review: stopped before Done", file=sys.stderr)
        return STOPPED
    print(report, flush=True)
    return 0


def _stop_on_done(context: ReviewContext, server: uvicorn.Server) -> None:
    """Wait for Done, then ask uvicorn to stop. It finishes the Done request first, so the page gets its answer."""
    context.done.sent.wait()
    server.should_exit = True


def dev_app() -> FastAPI:
    """The app for `just dev`: the project and the token come from environment variables the justfile sets."""
    project = Path(os.environ["CHANGE_REVIEW_PROJECT"])  # ".dev/project", a copy of the sample project
    context = open_review(project, os.environ.get("CHANGE_REVIEW_CHANGE", "004"))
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
