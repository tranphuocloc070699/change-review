"""A fake terminal program for `/terminal` (M13). Never a real agent (PLAN 4.3).

It writes its pid to .change-review/terminal.pid (so a test can see it stop), says it is ready, whether stdin is a
terminal (a pty), and the folder it runs in. Then, line by line: `size` -> "<cols>x<rows>", `exit` -> ends with code 3,
anything else -> "you said: <line>".
"""

import os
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
    else:
        say(f"you said: {line}")
