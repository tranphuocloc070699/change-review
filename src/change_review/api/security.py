"""Local only (PLAN 2.7): the token in the link becomes a cookie, and every /api route needs that cookie.

Another web page open in your browser can send requests to 127.0.0.1 too. It can't read the link the CLI printed, so it
has no token, and `SameSite=Strict` keeps the browser from sending our cookie with its requests.
One hole is left: for the browser every port of 127.0.0.1 is the same "site", so a page on http://127.0.0.1:3000 (the
dev server of the app you review) does send our cookie. So a request that names its `Origin` must name this page's own.
The host check (DNS rebinding) is Starlette's TrustedHostMiddleware, added in `api/app.py`.
`SecurityHeaders` puts four headers on every answer, so no other page can show ours in a frame.
"""

import secrets
from typing import Annotated

from fastapi import Cookie, Depends, Request
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from change_review.api.deps import AppDeps, get_deps
from change_review.core.errors import BadToken, OtherOrigin

COOKIE = "cr_token"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

# On every answer. The first two say the same thing, for new and for old browsers.
SECURITY_HEADERS = {
    "Content-Security-Policy": "frame-ancestors 'none'",  # no page may show ours in a frame (clickjacking)
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",  # a link you click in the chat doesn't tell that site our address
    "X-Content-Type-Options": "nosniff",  # the browser takes our Content-Type as it is, it doesn't guess
}


class SecurityHeaders:
    """Middleware: adds SECURITY_HEADERS to every HTTP answer, the refusals too (401, 403, the host check's 400).

    Plain ASGI, not `@app.middleware("http")`: that one wraps the answer's body, and /api/events and /api/chat stream.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Steps:
        1. Not HTTP (the terminal's WebSocket): pass it on as it is.
        2. HTTP: pass it on, and add the headers to the message that starts the answer.
        """
        # step 1
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # step 2
        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)


def require_token(
    request: Request,
    deps: Annotated[AppDeps, Depends(get_deps)],
    cr_token: Annotated[str | None, Cookie()] = None,
) -> None:
    """Let an /api request in only with the right cookie, and not from another web page.

    Steps:
    1. The cookie must hold the token -> else BadToken (401).
    2. A request that says where it comes from (`Origin`) must come from this page -> else OtherOrigin (403).
       No `Origin` is fine: the browser leaves it out on the page's own GETs, and curl has none.
    """
    # step 1
    check_cookie(cr_token, deps.token)
    # step 2
    origin = request.headers.get("origin")  # "http://127.0.0.1:8765", or None
    host = request.headers.get("host", "")  # "127.0.0.1:8765"
    if origin is not None and not is_own_origin(origin, host):
        raise OtherOrigin("This request comes from another page. Use the review page itself.")


def check_cookie(cr_token: str | None, expected: str) -> None:
    """No cookie or a wrong one -> BadToken (401). Used by every /api route and by the page at `/`."""
    if not is_right_token(cr_token, expected):
        raise BadToken("Open the page with the link `change-review open` printed (it has ?token=...).")


def is_own_origin(origin: str | None, host: str) -> bool:
    """True when `Origin` is the page this server sent: "http://127.0.0.1:8765" for the host "127.0.0.1:8765".

    A browser sets `Origin` itself and a page can't change it. Used by `require_token` and by the terminal's WebSocket.
    """
    return origin == f"http://{host}"


def is_right_token(given: str | None, expected: str) -> bool:
    if given is None:
        return False
    # compare_digest takes the same time for any wrong token, so timing can't reveal how much of it was right.
    return secrets.compare_digest(given.encode(), expected.encode())
