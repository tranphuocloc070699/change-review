"""WebSocket /api/terminal: the `/terminal` of the chat column (PLAN 6.4, M13).

This is a shell on your computer behind a socket, so it checks more than the other routes, before it opens:
the token cookie (as every /api route) and an `Origin` that is the page's own. A browser always sends `Origin` on a
WebSocket, and another site can't fake it, so a page from elsewhere can't open one even if it guessed the port.
The host check (TrustedHostMiddleware) runs before this too.

Frames: the page sends text, `{"type": "input", "data": "ls\\r"}` or `{"type": "resize", "rows": 30, "cols": 100}`;
the server sends the pty's output as bytes, and `{"type": "exit", "code": 0}` when the command ends.
"""

import asyncio
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from change_review.actions.terminal import start_terminal
from change_review.api.deps import AppDeps
from change_review.api.security import COOKIE, is_own_origin, is_right_token
from change_review.core.errors import ActionRefused
from change_review.core.ports import TerminalSession

router = APIRouter()

POLICY_VIOLATION = 1008  # the WebSocket close code for "you may not" (RFC 6455 7.4.1)
START_SIZE = (24, 80)  # rows, cols until the page sends its real size


@router.websocket("/terminal")
async def terminal(websocket: WebSocket) -> None:
    """Steps:
    1. Refuse before opening: wrong or no token, or an Origin that is not this page.
    2. Open, start the command (a missing tool closes with its message).
    3. Pump both ways until one side ends; then stop the command.
    """
    deps: AppDeps = websocket.app.state.deps
    # step 1
    if not _allowed(websocket, deps.token):
        await websocket.close(code=POLICY_VIOLATION)
        return
    # step 2
    await websocket.accept()
    rows, cols = START_SIZE
    try:
        session = await asyncio.to_thread(start_terminal, deps.context, rows, cols)
    except ActionRefused as refused:
        await websocket.send_text(json.dumps({"type": "error", "message": str(refused)}))
        await websocket.close()
        return
    # step 3
    try:
        await _pump(websocket, session)
    finally:
        await asyncio.to_thread(session.close)


def _allowed(websocket: WebSocket, token: str) -> bool:
    host = websocket.headers.get("host", "")  # "127.0.0.1:8765"
    origin = websocket.headers.get("origin")  # "http://127.0.0.1:8765"
    if not is_own_origin(origin, host):
        return False
    return is_right_token(websocket.cookies.get(COOKIE), token)


async def _pump(websocket: WebSocket, session: TerminalSession) -> None:
    """Output to the page and keys to the command, at the same time; the first one to end stops the other."""
    to_page = asyncio.create_task(_output_to_page(websocket, session))
    to_command = asyncio.create_task(_keys_to_command(websocket, session))
    done, pending = await asyncio.wait({to_page, to_command}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    for task in done:
        task.result()  # an unexpected error shows in the server log, not silently


async def _output_to_page(websocket: WebSocket, session: TerminalSession) -> None:
    while True:
        data = await asyncio.to_thread(session.read)
        if data == b"":
            break
        await websocket.send_bytes(data)
    code = await asyncio.to_thread(session.wait)
    await websocket.send_text(json.dumps({"type": "exit", "code": code}))
    await websocket.close()


async def _keys_to_command(websocket: WebSocket, session: TerminalSession) -> None:
    try:
        while True:
            message: dict[str, Any] = json.loads(await websocket.receive_text())
            if message.get("type") == "input":
                await asyncio.to_thread(session.write, str(message["data"]).encode())
            if message.get("type") == "resize":
                await asyncio.to_thread(session.resize, int(message["rows"]), int(message["cols"]))
    except WebSocketDisconnect:
        return
