"""The page itself: `/` (index.html) and `/assets/*` (the built JS and CSS), from the package's web_dist/ folder.

`/?token=...` is the link the CLI prints: it checks the token, stores it in a cookie, and redirects to `/`, so the token
leaves the address bar and the browser history.
"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends
from fastapi.responses import FileResponse, RedirectResponse, Response

from change_review.api.deps import AppDeps, get_deps
from change_review.api.error_handler import problem
from change_review.api.security import COOKIE, check_cookie, is_right_token
from change_review.core.errors import BadToken

# Built by `just web-build` (Vite's outDir); the wheel ships it (PLAN section 3).
WEB_DIST = Path(__file__).resolve().parents[2] / "web_dist"

router = APIRouter()


@router.get("/", include_in_schema=False)
def index(
    deps: Annotated[AppDeps, Depends(get_deps)],
    token: str | None = None,
    cr_token: Annotated[str | None, Cookie()] = None,
) -> Response:
    """The page for a browser that has the token, in the link or in the cookie.

    Steps:
    1. Token in the link: right -> set the cookie and redirect to `/`; wrong -> 401.
    2. No token in the link: the cookie must be right.
    3. Send index.html (or say how to build it).
    """
    # step 1
    if token is not None:
        if not is_right_token(token, deps.token):
            raise BadToken("This link's token is wrong. Use the link of the latest `change-review open`.")
        redirect = RedirectResponse("/", status_code=303)
        redirect.set_cookie(COOKIE, token, httponly=True, samesite="strict", path="/")
        return redirect
    # step 2
    check_cookie(cr_token, deps.token)
    # step 3
    page = WEB_DIST / "index.html"
    if not page.is_file():
        return problem(503, "The page is not built. Run `just web-build` in the change-review folder.")
    return FileResponse(page)
