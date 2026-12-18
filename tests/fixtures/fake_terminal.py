"""A fake terminal program for `/terminal` (M13). Never a real agent (PLAN 4.3).

It writes its pid to .change-review/terminal.pid (so a test can see it stop), says it is ready, whether stdin is a
terminal (a pty), and the folder it runs in. Then, line by line: `size` -> "<cols>x<rows>", `exit` -> ends with code 3,
anything else -> "you said: <line>".

M36: a line with the page's end marker (`echo "[change-review] exit $?"`) is an install that ended well: when
FAKE_INSTALL names a file, a fake tool is written there first ("1 passed"), then it prints "[change-review] exit 0".
"""

import os
import stat
import sys
from pathlib import Path


def say(line: str) -> None:
    print(line, flush=True)


pid_file = Path(".change-review/terminal.pid")
pid_file.parent.mkdir(exist_ok=True)
pid_file.write_text(str(os.getpid()))
say("fake terminal ready")
say(f"tty: {sys.stdin.isatty()}")
say(f"cwd: {Path.cwd()}")
for raw in sys.stdin:
    line = raw.strip()
    if line == "size":
        size = os.get_terminal_size(sys.stdin.fileno())
        say(f"{size.columns}x{size.lines}")
    elif line == "exit":
        sys.exit(3)
    elif "[change-review] exit" in line:
        say(f"you said: {line}")
        installed = os.environ.get("FAKE_INSTALL")
        if installed:
            tool = Path(installed)
            tool.parent.mkdir(parents=True, exist_ok=True)
            tool.write_text(f'#!/bin/sh\necho "{tool.name} $* in $(pwd)"\necho "1 passed"\n')
            tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
        say("[change-review] exit 0")
    else:
        say(f"you said: {line}")
