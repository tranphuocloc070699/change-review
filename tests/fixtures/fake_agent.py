"""A fake chat agent for the sample project. Never calls a real AI (PLAN 4.3).

The prompt comes as the last argument, or on stdin when there is none. The message is the prompt's last line, and it
picks what to do:

`hello` -> "**Hi** from the fake agent" and the folder it runs in.
`edit src/app/maven.py` -> puts a first line "# rewritten in chat" in that project file, as an agent edits (M27).
`slow` -> three lines, 0.3 s apart. `sleep N` -> sleeps N seconds. `echo-prompt` -> prints the whole prompt.
`code-block` -> a fenced Python block with a `def` (M11's colors).
M34, pieces without a newline: `partial` -> "thinking", 1 s, then " done"; `half-bold` -> "**bo", 1.5 s, then "ld**";
`burst` -> 300 characters at once, then 1.5 s before the end; `long` -> 80 paragraphs, 0.05 s apart.
`Print only the JSON.` (the notes prompt's last line, M29) -> a review as JSON, with one line note and one question
on the first changed file of the diff (a goal question of one feature, with a takeaway: M31). How, from
`.change-review/fake-notes`: `good` (the default), `bad-once` (a note past the end of the file, then `good` next
time), `bad` (always that), `slow` (30 lines 0.2 s apart first),
`slow-short` (3 lines 0.3 s apart first), `quiet` (30 s with no output first, like an agent that thinks).
"""

import json
import re
import sys
import time
from pathlib import Path


def say(line: str) -> None:
    print(line, flush=True)


def write(text: str) -> None:
    """Print without a newline, at once (M34)."""
    sys.stdout.write(text)
    sys.stdout.flush()


def notes(prompt: str) -> None:
    mode_file = Path(".change-review/fake-notes")
    mode = mode_file.read_text().strip() if mode_file.is_file() else "good"
    changed = [path for path in re.findall(r"^\+\+\+ b/(.+)$", prompt, re.MULTILINE) if not path.startswith("docs/")]
    first = changed[0] if changed else "README.md"
    if mode == "slow":
        for n in range(30):
            say(f"thinking {n}")
            time.sleep(0.2)
    if mode == "quiet":
        time.sleep(30)
    if mode == "slow-short":
        for n in range(3):
            say(f"thinking {n}")
            time.sleep(0.3)
    line = 1
    if mode in ("bad", "bad-once"):
        line = 9999
    if mode == "bad-once":
        mode_file.write_text("good")
    review = {
        "change": "000",
        "title": "Notes by the fake agent",
        "questions": [
            {
                "kind": "goal",
                "feature": "The first line",
                "takeaway": "So: line 1 starts the file.",
                "file": first,
                "lines": [1, 1],
                "question": "What does line 1 do?",
                "answer": "It starts the file.",
                "common_mistake": "Thinking it is a comment.",
                "choices": ["It starts the file.", "Nothing."],
                "correct": [0],
            }
        ],
        "line_notes": [{"file": first, "line": line, "note": "The **first** line."}],
    }
    say("Reading the diff…")
    say("```json")
    say(json.dumps(review, indent=2))
    say("```")


prompt = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()
lines = [line for line in prompt.splitlines() if line.strip()]
message = lines[-1].strip() if lines else ""
words = message.split()
order = words[0] if words else ""

if message == "Print only the JSON.":
    notes(prompt)
elif order == "hello":
    say("**Hi** from the fake agent")
    say(f"I run in {Path.cwd()}")
elif order == "edit":
    path = Path(words[1])
    path.write_text(f"# rewritten in chat\n{path.read_text()}")
    say(f"I changed {path}.")
elif order == "slow":
    for n in range(1, 4):
        say(f"line {n}")
        time.sleep(0.3)
elif order == "sleep":
    time.sleep(float(words[1]))
    say("woke up")
elif order == "code-block":
    say("Here it is:")
    say("```python")
    say("def greet(name: str) -> str:")
    say('    return f"hi {name}"')
    say("```")
elif order == "partial":
    write("thinking")
    time.sleep(1)
    say(" done")
elif order == "half-bold":
    write("Here is **bo")
    time.sleep(1.5)
    say("ld** text.")
elif order == "burst":
    write("word " * 60)  # 300 characters
    time.sleep(1.5)
elif order == "long":
    for n in range(1, 81):
        say(f"line {n} of a long answer\n")  # a paragraph each: the answer grows taller than the chat
        time.sleep(0.05)
elif order == "echo-prompt":
    say(prompt)
else:
    say(f"fake agent: I don't know '{message}'")
