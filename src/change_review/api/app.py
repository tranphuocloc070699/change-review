"""create_app(deps): the wiring of the server. Middleware, error handlers and routes, nothing else.

The CLI (through server.py) and the tests both call it, each with their own AppDeps. `api_schema()` gives the same
routes' OpenAPI schema without any deps, for `just gen-types` (PLAN 2.6).
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from change_review import __version__
from change_review.actions.events import watch_review_files
from change_review.api.deps import AppDeps
from change_review.api.error_handler import add_error_handlers
from change_review.api.routes import (
    changes,
    chat,
    diagram,
    events,
    files,
    notes,
    page,
    picks,
    review,
    run,
    settings,
    terminal,
)
from change_review.api.security import ALLOWED_HOSTS, SecurityHeaders, require_token


def create_app(deps: AppDeps) -> FastAPI:
    """The FastAPI app for one review.

    Steps:
    1. Keep the deps where routes find them (`get_deps`).
    2. Wire the middleware, the error handlers and the routes (`_wired_app`).
    """
    app = _wired_app()
    # step 1
    app.state.deps = deps
    return app


def api_schema() -> dict[str, Any]:
    """The OpenAPI schema of every route: `just gen-types` turns it into web/src/api/schema.d.ts."""
    return _wired_app().openapi()


def _wired_app() -> FastAPI:
    """Everything but the deps.

    Steps:
    1. Watch the change's files while the server runs (`_lifespan`).
    2. Refuse any Host header but 127.0.0.1 and localhost (DNS rebinding) -> 400. Security headers on every answer.
    3. Turn every error into one problem+json shape.
    4. Every /api route needs the token cookie; the page and its assets come last.
    """
    # step 1
    app = FastAPI(title="change-review", version=__version__, lifespan=_lifespan)
    # step 2
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
    # Added last, so it is the outer one: the host check's own 400 gets the headers too.
    app.add_middleware(SecurityHeaders)
    # step 3
    add_error_handlers(app)
    # step 4
    api = APIRouter(prefix="/api", dependencies=[Depends(require_token)])
    api.include_router(review.router)
    api.include_router(events.router)
    api.include_router(run.router)
    api.include_router(chat.router)
    api.include_router(settings.router)
    api.include_router(files.router)
    api.include_router(diagram.router)
    api.include_router(changes.router)
    api.include_router(picks.router)
    api.include_router(notes.router)
    app.include_router(api)
    # The terminal's WebSocket checks the token and the Origin itself, before it opens (routes/terminal.py).
    app.include_router(terminal.router, prefix="/api")
    app.include_router(page.router)
    # The built JS and CSS. No token needed: they are the same for everyone and hold no data.
    app.mount("/assets", StaticFiles(directory=page.WEB_DIST / "assets", check_dir=False), name="assets")
    return app


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """While the server runs: the event hub knows the server's loop, and a task watches the change's files.

    TestClient without `with` never runs this, so API tests have no watcher; the browser tests' real server has one.
    """
    deps: AppDeps = app.state.deps
    deps.events.start(asyncio.get_running_loop())
    stop = asyncio.Event()
    watcher = asyncio.create_task(watch_review_files(deps.context, deps.events, stop, shown=deps.shown))
    yield
    stop.set()
    await watcher
