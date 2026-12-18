"""The `change-review` command. Reads the arguments, calls one action, and turns its errors into exit codes.

`open`, `commit` and `branch` serve the page of what changed: your work, one commit, a branch (M27). `check`, `schema`
and `init` are for the agent that writes the review file; `off` undoes `init` (M24).
"""

import argparse
import json
import sys
from pathlib import Path

from change_review import __version__
from change_review.actions.check import check_change
from change_review.actions.init_project import init_project
from change_review.actions.notes import notes_command
from change_review.actions.sources import Session, open_branch, open_commit, open_work
from change_review.actions.turn_off import turn_off
from change_review.core.errors import AppError
from change_review.core.models import review_schema
from change_review.server import DEFAULT_PORT, serve


def main(argv: list[str] | None = None) -> int:
    """Run the command and return its exit code.

    Steps:
    1. Describe the arguments.
    2. Parse them (argparse prints the version and exits for `--version`).
    3. Run the command. Any AppError -> its message on stderr, exit 1.
    """
    # step 1
    parser = _parser()
    # step 2
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    # step 3
    try:
        return COMMANDS[args.command](args)
    except AppError as error:
        print(f"change-review: {error.detail}", file=sys.stderr)
        return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="change-review", description="Understand and test what changed, from git.")
    # "change-review 0.1.0"
    parser.add_argument("-V", "--version", action="version", version=f"change-review {__version__}")
    commands = parser.add_subparsers(dest="command")

    open_command = commands.add_parser("open", help="Open the page of your uncommitted changes (untracked files too).")
    open_command.add_argument("--base", default="HEAD", help="compare with this branch or commit; default HEAD")
    _page_options(open_command)

    commit_command = commands.add_parser("commit", help="Open the page of one commit, e.g. `commit HEAD`.")
    commit_command.add_argument("ref", help="the commit: HEAD, 3f2a9c4, a tag")
    _page_options(commit_command)

    branch_command = commands.add_parser("branch", help="Review a branch before you pull it, e.g. `branch origin/x`.")
    branch_command.add_argument("ref", help="the branch: origin/feature-x, feature-x, or a commit")
    branch_command.add_argument("--base", default="HEAD", help="what you would pull it into; default HEAD")
    branch_command.add_argument("--no-fetch", action="store_true", help="don't `git fetch` the ref's remote first")
    _page_options(branch_command)

    check_command = commands.add_parser("check", help="Check a review file before you say a change is ready.")
    check_command.add_argument("number", nargs="?", help="the change number: 004 or 4; default the newest")
    notes_command_parser = commands.add_parser(
        "notes", help="Ask the chat agent to write the notes of a change that has no review file."
    )
    notes_command_parser.add_argument("photo", nargs="?", help="a photo's number, 004; default all uncommitted work")
    commands.add_parser("schema", help="Print the JSON Schema of a review.json.")
    commands.add_parser("init", help="Set this folder up: settings, notes folder, AGENTS.md block, Claude Code skill.")
    off_command = commands.add_parser("off", help="Undo `init`: agents stop writing review files; your data stays.")
    off_command.add_argument("--all", action="store_true", help="also delete change-review.toml and .change-review/")
    off_command.add_argument("--yes", action="store_true", help="with --all: don't ask first")
    return parser


def _page_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("--port", type=_port, default=DEFAULT_PORT, help="default 8765; 0 = any free port")
    command.add_argument("--no-browser", action="store_true", help="print the link, don't open a browser")


def _port(text: str) -> int:
    """`--port 8765` -> 8765. Not a number, or not a port -> argparse prints the usage line and exits 2."""
    try:
        port = int(text)  # "8765" -> 8765
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"'{text}' is not a number") from error
    if port < 0 or port > 65535:
        raise argparse.ArgumentTypeError(f"{port} is not a port: use 0 to 65535")
    return port


def _open(args: argparse.Namespace) -> int:
    """`change-review open [--base main]`: what changed on disk, served until Ctrl+C. Nothing changed -> exit 1."""
    return _serve(open_work(Path.cwd(), base=args.base), args)


def _commit(args: argparse.Namespace) -> int:
    """`change-review commit HEAD`: what one commit changed, from a worktree of it."""
    return _serve(open_commit(Path.cwd(), args.ref), args)


def _branch(args: argparse.Namespace) -> int:
    """`change-review branch origin/feature-x`: what a branch changed since it left `--base`, from a worktree."""
    return _serve(open_branch(Path.cwd(), args.ref, base=args.base, fetch=not args.no_fetch), args)


def _serve(session: Session, args: argparse.Namespace) -> int:
    """Print where the session's files are, then serve the page."""
    for line in session.lines:
        print(line, flush=True)
    return serve(session.context, port=args.port, open_browser=not args.no_browser)


def _check(args: argparse.Namespace) -> int:
    """`change-review check [004]`: one line per problem; exit 1 if any is an error."""
    result = check_change(Path.cwd(), args.number)
    for line in result.lines():
        print(line)
    return 1 if result.errors else 0


def _notes(args: argparse.Namespace) -> int:
    """`change-review notes [004]`: the agent's output as it comes, then where the notes went. Problems -> exit 1."""
    where = notes_command(Path.cwd(), args.photo, _print_line)
    print(f"wrote {where}")
    return 0


def _print_line(line: str) -> None:
    print(line, flush=True)


def _schema(args: argparse.Namespace) -> int:
    print(json.dumps(review_schema(), indent=2))
    return 0


def _init(args: argparse.Namespace) -> int:
    for line in init_project(Path.cwd()):
        print(line)
    return 0


def _off(args: argparse.Namespace) -> int:
    """`change-review off [--all]`. `--all` asks first, and a "no" changes nothing at all."""
    if args.all and not args.yes:
        try:
            answer = input(
                "Delete change-review.toml and .change-review/? Your chats, answers and photos go too. [y/N] "
            )
        except EOFError:  # no one to answer: a script, a pipe
            print("\nchange-review: No answer, so nothing changed. Add --yes to skip the question.", file=sys.stderr)
            return 1
        if answer.strip().lower() not in ("y", "yes"):
            print("Nothing changed.")
            return 1
    for line in turn_off(Path.cwd(), everything=args.all):
        print(line)
    return 0


COMMANDS = {
    "open": _open,
    "commit": _commit,
    "branch": _branch,
    "check": _check,
    "notes": _notes,
    "schema": _schema,
    "init": _init,
    "off": _off,
}
