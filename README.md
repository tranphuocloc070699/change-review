# change-review

A local page to review a change an AI agent wrote, one step at a time.

The agent does not edit your code. It writes each file into `docs/project-files/` and describes the change in a
`NNN-*.review.json` file. You run `change-review open 004`, a page opens in your browser, and you Accept, mark
"I typed it" or Reject each step and each test. Your real project changes only when you click Accept.

The page also shows a diff of every file, runs your test command, and has a chat with a CLI agent and a terminal.

## Install

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```sh
uv tool install change-review
change-review --version
```

To try it without installing:

```sh
uvx change-review open 004
```

macOS and Linux only. Windows is not supported: the terminal in the page needs a pty.

## Quick start

Run these in your project folder.

1. Set the project up, once:

   ```sh
   change-review init
   ```

   It writes `change-review.toml` (every setting, commented out), makes `docs/project-files/` and
   `docs/project-files/changes/`, adds its rules to `AGENTS.md`, writes a Claude Code skill, and adds
   `.change-review/` to `.gitignore`. It is safe to run again.

2. Ask your agent for a change. Following the rules in `AGENTS.md`, it writes the files under `docs/project-files/`
   and a review file such as `docs/project-files/changes/004-maven-tests.review.json`.

3. Open the review:

   ```sh
   change-review open 004
   ```

   It prints `Review page: http://127.0.0.1:8765/?token=...` and opens that link.

## Commands

| Command | What it does |
|---|---|
| `change-review init` | Sets the folder up (step 1 above). |
| `change-review open 004` | Serves the review page of change 004 until Ctrl+C. |
| `change-review open 004 --wait` | The same, but ends when you click Done and prints the report. For an agent that waits for your review. |
| `change-review open 004 --no-browser` | Only prints the link. |
| `change-review open 004 --port 0` | Lets the system pick a free port (default 8765). |
| `change-review status 004` | Prints the report: your decisions, your reasons, the edits made in the chat. |
| `change-review check 004` | Checks a change before the agent says it is ready. Exit code 1 if it finds an error. |
| `change-review schema` | Prints the JSON Schema of a review.json. |

Exit codes: 0 for success, 1 for an error (one line on stderr), 2 for wrong arguments, 130 when `open --wait` is
stopped before Done.

## Settings

`change-review.toml` in the project folder. Every field is optional. `change-review init` writes the file with all
defaults, among them:

- `test_command`: what "Run tests" runs. Default `["just", "test"]`.
- `[chat] command`: the CLI agent behind the chat.
- `[terminal] command`: what the terminal starts. Default: your shell.

## Security

The page can change files and run commands as you, so the server is closed to everything but your own browser tab:

- It listens on 127.0.0.1 only.
- The link has a random token, made new on every run. Without it every request is refused.
- Requests from other web pages are refused, also pages on another local port.
- A review file can only name files inside your project, and never files in `.git/`.

The commands in `change-review.toml` run as you. Read that file in a project you cloned before you click Run tests,
the same as you would read its `justfile` or its npm scripts.

[SECURITY.md](https://github.com/tranphuocloc070699/change-review/blob/main/SECURITY.md) has the full list, the known limits, and how to report a problem.

## Development

Clone the repository. You need [uv](https://docs.astral.sh/uv/), [just](https://just.systems/) and Node.js 20 or
newer.

```sh
just setup   # Python and web dependencies, Chromium for the browser tests
just check   # lint, web lint, web tests, web build, types check, all tests
just build   # the wheel and the sdist in dist/, with a list of what is in them
just dev     # the server on a copy of the sample project; open the link it prints
```

`just` alone lists every command.

The licenses of the fonts and JavaScript packages inside the built page are in `THIRD_PARTY_LICENSES`, in the
installed package.
