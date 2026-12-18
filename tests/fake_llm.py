"""A fake model API for the chat tests (M34): it answers like OpenAI's chat completions, streamed, on 127.0.0.1.

`any-llm` is pointed at it with `base_url`, so no test talks to a real AI (PLAN 4.3).
"""

import json
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@contextmanager
def fake_llm(pieces: list[str], pause: float = 0.2) -> Generator[str]:
    """Serve an answer in `pieces`, `pause` seconds apart. Yields the base URL: "http://127.0.0.1:53122/v1"."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("content-length", "0")))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for n, piece in enumerate(pieces):
                if n > 0:
                    time.sleep(pause)
                self._event({"role": "assistant", "content": piece}, None)
            self._event({}, "stop")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

        def _event(self, delta: dict[str, str], finish: str | None) -> None:
            chunk = {
                "id": "fake-1",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": "fake-model",
                "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
            }
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.flush()

        def log_message(self, format: str, *args: object) -> None:
            pass  # quiet in the test output

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()
