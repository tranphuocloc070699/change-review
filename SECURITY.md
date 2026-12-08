# Security

change-review runs a small web server on your computer. Its page can change files in your project and run commands
as you: your test command, a chat agent, and a terminal. This file says how the server keeps other people and other
web pages out, what it trusts, and where it has limits.

File names below are inside the package, `src/change_review/`.

## How it stays safe

The checks, in the order a request meets them.

1. The server listens on 127.0.0.1 only (`server.py`). Other computers on your network can't reach it. There is no
   option to change this.

2. Every run makes a new random token, 24 random bytes (`server.py`). The token is in the link the command prints:
   `http://127.0.0.1:8765/?token=...`. A program that can't read your terminal doesn't know it.

3. The first request with the right token gets a `303` redirect to `/` (`api/routes/page.py`). So the token leaves
   the address bar, and later pages you open don't see it.

4. The same answer stores the token in a cookie, `cr_token`. The cookie is `HttpOnly`, so scripts in the page can't
   read it, and `SameSite=Strict`, so the browser doesn't send it with requests that start on another site. Every
   `/api` route and the page itself need this cookie, or they answer `401` (`api/security.py`).

5. The `Host` header must be `127.0.0.1` or `localhost`, or the answer is `400` (`api/app.py`). This stops DNS
   rebinding: a website that points its own name at 127.0.0.1 to reach your local servers.

6. A request that carries an `Origin` header must come from the review page itself, or the answer is `403`
   (`api/security.py`, `is_own_origin`). Browsers count every port of 127.0.0.1 as the same site, so
   `SameSite=Strict` alone doesn't stop a page on `http://127.0.0.1:3000`, for example the dev server of the app you
   are reviewing. The terminal's WebSocket checks the cookie and the `Origin` too, before it opens
   (`api/routes/terminal.py`).

7. Every answer has four headers (`api/security.py`, `SecurityHeaders`):
   `Content-Security-Policy: frame-ancestors 'none'` and `X-Frame-Options: DENY`, so no other page can show the
   review page in a frame and trick you into a click; `Referrer-Policy: no-referrer`; and
   `X-Content-Type-Options: nosniff`.

8. Paths stay inside the project (`core/paths.py`). A file path in a review.json must be relative and must not climb
   out with `..`. A path in `.git/`, in any letter case, is refused: git runs what its config and hooks say, so a
   file written there is code that runs later (`adapters/review_store.py`). The file view of the page follows the
   same rules (`actions/files.py`).

9. Commands start from a list of arguments, never through a shell (`adapters/test_runner.py`,
   `adapters/chat_agent.py`, `adapters/pty_terminal.py`, `adapters/git_status.py`). Your chat message is one argument
   or goes to the agent's standard input, so a message can't add a second command.

10. The review.json is written by an AI agent, so the server treats it as input it doesn't trust. It is checked
    against a fixed shape and the path rules each time it is loaded (`core/models.py`, `adapters/review_store.py`).
    The page shows code and chat answers as text, never as HTML.

The server logs warnings and errors only, so the link with the token is not written to a log.

## What it trusts

- You, and every program that runs as you. A program with your user account can read your files without this tool.
- `change-review.toml` in the project folder. Its `test_command`, `[chat] command` and `[terminal] command` run as
  you when you click Run tests, send a chat message, or open the terminal. In a repository you cloned, read this
  file first, the same as you would read its `justfile` or its npm scripts.
- The chat agent you configured. It runs in your project folder with the rights its own settings give it. The page
  warns you when the agent changed project files, but it doesn't undo the change.
- Your browser, and its extensions.

Anyone who has the token can do what you can do in the page, and that includes the terminal. Don't share the link
while the server runs. It stops working when the command ends.

## Known limits

- On Linux, other users of the same computer may see the token for a moment. The command opens your browser with
  the link as an argument, and on many systems every user can list the arguments of running programs (`ps`). On a
  shared machine, use `change-review open 004 --no-browser` and open the link yourself.
- The cookie belongs to 127.0.0.1, not to one port: browsers don't separate cookies by port. Two results follow.
  If you run two reviews at once, the second link replaces the first one's cookie, and the first page answers `401`
  until you open its link again. And the browser also sends the cookie to any other server you open on 127.0.0.1
  while a review runs, so that server could read the token.
- The path rules look at the text of a path. A symlink inside your project that points outside it is followed.
- A file path in the page's file view can be any file in the project folder, also ones git ignores, such as `.env`.
  Only someone with the token can ask for it.
- Windows is not supported. The terminal needs a pty, which Windows doesn't have in this form.
- The server speaks plain HTTP. The traffic stays inside your computer.

## Reporting a problem

Please report it privately on GitHub: https://github.com/tranphuocloc070699/change-review/security/advisories/new

Don't put details of a security problem in a public issue.
