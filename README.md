# change-review

A local page to understand and test what changed in your project, built from `git diff`.

Your agent edits your files the normal way. With each change it also writes a small `NNN-*.review.json`: a title,
notes beside the lines it changed, and a few questions about the change. You run `change-review open`, a page opens in
your browser, and you read each changed file as a diff with its notes, answer the questions, run your tests, and ask a
chat agent about the code. You keep or drop the work with git, as usual.

It also opens one commit (`change-review commit HEAD`) or a coworker's branch before you pull it
(`change-review branch origin/feature-x`).

## Install

Your project can be in any language: change-review only needs git. Install it once per computer, one of two ways.

With [Homebrew](https://brew.sh/):

```sh
brew install tranphuocloc070699/tap/change-review
change-review --version
```

Or with [uv](https://docs.astral.sh/uv/), which downloads a Python for it if you have none:

```sh
uv tool install change-review
change-review --version
```

To try it without installing (the first run downloads its packages, so it takes a minute):

```sh
uvx change-review open
```

macOS and Linux only. Windows is not supported: the terminal in the page needs a pty.

## Quick start

Run these in your project folder.

1. Set the project up, once:

   ```sh
   change-review init
   ```

   It writes `change-review.toml` (every setting, commented out), makes `docs/project-files/changes/` for the review
   files, adds its rules to `AGENTS.md` and `CHANGE_REVIEW.md`, makes `CLAUDE.md` and `GEMINI.md` import `AGENTS.md`,
   writes a Claude Code skill in `.claude/skills/change-review/`, and adds `.change-review/` to `.gitignore`. It is
   safe to run again.

   Commit these files, so your first review shows only your agent's change:

   ```sh
   git add change-review.toml AGENTS.md CHANGE_REVIEW.md CLAUDE.md GEMINI.md .claude/skills .gitignore
   git commit -m "Set up change-review"
   ```

2. Ask your agent for a change. It edits your files, and following the rules in `AGENTS.md` it writes a review file
   such as `docs/project-files/changes/004-maven-tests.review.json`.

3. Open the page:

   ```sh
   change-review open
   ```

   It prints `Review page: http://127.0.0.1:8765/?token=...` and opens that link. The page shows every file git sees
   as changed since `HEAD`, new untracked files included. An agent that wrote no review file still gets the diff.

## Commands

| Command | What it does |
|---|---|
| `change-review init` | Sets the folder up (step 1 above). |
| `change-review open` | Serves the page of your uncommitted changes until Ctrl+C. |
| `change-review open --base main` | The same, compared with `main` instead of `HEAD`. |
| `change-review commit HEAD` | Serves the page of one commit, compared with its parent. Several reviews in it: pick one under the title. |
| `change-review branch origin/feature-x` | Serves the page of a branch since it left `HEAD` (`--base` to change that), after a `git fetch`. |
| `change-review check 004` | Checks a review file before the agent says the change is ready. Exit code 1 if it finds an error. |
| `change-review notes` | Asks the chat agent to write the notes of a change that has no review file. |
| `change-review schema` | Prints the JSON Schema of a review.json. |
| `change-review off` | Removes the rules `init` added; `--all` also deletes the settings and `.change-review/`. |

`open`, `commit` and `branch` also take `--no-browser` (only print the link) and `--port 0` (let the system pick a
free port; the default is 8765). A commit or a branch is checked out in `.change-review/worktrees/`, so your own
folder is never touched.

Exit codes: 0 for success, 1 for an error (one line on stderr, for example "Nothing changed since HEAD."), 2 for wrong
arguments.

## Settings

`change-review.toml` in the project folder. Every field is optional. `change-review init` writes the file with all
defaults, among them:

- `test_command`: what "Run tests" runs. Default `["just", "test"]`.
- `test_folder`: where it runs, from the project. Default `"."`.
- `notes_dir`: where the agent writes its review files. Default `"docs/project-files/changes"`.
- `[chat] command`: the CLI agent behind the chat.
- `[terminal] command`: what the terminal starts. Default: your shell.

## Security

The page can change files and run commands as you, so the server is closed to everything but your own browser tab:

- It listens on 127.0.0.1 only.
- The link has a random token, made new on every run. Without it every request is refused.
- Requests from other web pages are refused, also pages on another local port.
- A review file can only name files inside your project, and never files in `.git/`. The page never shows `.git/`
  or `.change-review/`.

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
just release 0.2.0 # ship: bump, check, build, PyPI upload (token in .env), Homebrew formula, push repo + tap
just formula # only the formula: packaging/homebrew/change-review.rb for the version in dist/ (after the upload)
just dev     # the server on a git copy of the sample project with change 004; open the link it prints
```

`just` alone lists every command.

The licenses of the fonts and JavaScript packages inside the built page are in `THIRD_PARTY_LICENSES`, in the
installed package.
