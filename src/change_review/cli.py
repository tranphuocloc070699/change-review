"""The `change-review` command. Reads the arguments, calls one action, and turns its errors into exit codes.

`open` serves the page (M2; `--wait` M7). `status`, `check`, `schema` and `init` are for the terminal agent (M7).
"""

import argparse
import json
import sys
from pathlib import Path

from change_review import __version__
from change_review.actions.check import check_change
from change_review.actions.done import status_report
from change_review.actions.init_project import init_project
from change_review.actions.review_context import open_review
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
    parser = argparse.ArgumentParser(prog="change-review", description="Review a change an AI agent wrote.")
    # "change-review 0.1.0"
    parser.add_argument("-V", "--version", action="version", version=f"change-review {__version__}")
    commands = parser.add_subparsers(dest="command")

    open_command = commands.add_parser("open", help="Open the review page of one change, e.g. `open 004`.")
    open_command.add_argument("number", help="the change number: 004 or 4")
    open_command.add_argument("--port", type=_port, default=DEFAULT_PORT, help="default 8765; 0 = any free port")
    open_command.add_argument("--no-browser", action="store_true", help="print the link, don't open a browser")
    open_command.add_argument("--wait", action="store_true", help="end when you click Done and print the report")

    status_command = commands.add_parser("status", help="Print the report of one change: decisions, reasons, edits.")
    status_command.add_argument("number", help="the change number: 004 or 4")
    check_command = commands.add_parser("check", help="Check one change before you say it is ready.")
    check_command.add_argument("number", help="the change number: 004 or 4")
    commands.add_parser("schema", help="Print the JSON Schema of a review.json.")
    commands.add_parser("init", help="Set this folder up: settings, folders, AGENTS.md block, Claude Code skill.")
    return parser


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
    """`change-review open 004`: check the review file, then serve the page until Ctrl+C.

    Steps:
    1. The project is the folder you run the command in.
    2. Find and load the review: a wrong number or a broken file stops here, before any server starts.
    3. Serve.
    """
    # step 1
    project = Path.cwd()  # "/work/test-manager"
    # step 2
    context = open_review(project, args.number)
    # step 3
    return serve(context, port=args.port, open_browser=not args.no_browser, wait=args.wait)


def _status(args: argparse.Namespace) -> int:
    """`change-review status 004`: the report Done would send, for an agent that can't wait in the background."""
    print(status_report(open_review(Path.cwd(), args.number)))
    return 0


def _check(args: argparse.Namespace) -> int:
    """`change-review check 004`: one line per problem; exit 1 if any is an error."""
    result = check_change(Path.cwd(), args.number)
    for line in result.lines():
        print(line)
    return 1 if result.errors else 0


def _schema(args: argparse.Namespace) -> int:
    print(json.dumps(review_schema(), indent=2))
    return 0


def _init(args: argparse.Namespace) -> int:
    for line in init_project(Path.cwd()):
        print(line)
    return 0


COMMANDS = {"open": _open, "status": _status, "check": _check, "schema": _schema, "init": _init}
