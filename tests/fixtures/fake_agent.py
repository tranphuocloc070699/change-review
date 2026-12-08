"""A fake chat agent for the sample project. Never calls a real AI (PLAN 4.3).

The prompt comes as the last argument, or on stdin when there is none. The message is the prompt's last line, and it
picks what to do:

`hello` -> "**Hi** from the fake agent" and the folder it runs in.
`edit-note maven` -> rewrites maven's file in project-files; in the review.json adds an `edits` entry and sets `open`.
`edit-silent maven` -> rewrites maven's file in project-files only.
`touch-project` -> writes src/app/maven.py in the project.
`slow` -> three lines, 0.3 s apart. `sleep N` -> sleeps N seconds. `echo-prompt` -> prints the whole prompt.
`code-block` -> a fenced Python block with a `def` (M11's colors).
"""

import json
import sys
import time
from pathlib import Path

AI = Path("docs/project-files")
REVIEW = AI / "changes/004-maven-tests.review.json"


def say(line: str) -> None:
    print(line, flush=True)


prompt = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()
lines = [line for line in prompt.splitlines() if line.strip()]
message = lines[-1].strip() if lines else ""
words = message.split()
order = words[0] if words else ""

if order == "hello":
    say("**Hi** from the fake agent")
    say(f"I run in {Path.cwd()}")
elif order in ("edit-note", "edit-silent"):
    step_id = words[1]
    review = json.loads(REVIEW.read_text())
    for step in review["steps"]:
        if step["id"] != step_id:
            continue
        (AI / step["file"]).write_text(f"# rewritten in chat\n{(AI / step['file']).read_text()}")
        if order == "edit-note":
            step.setdefault("edits", []).append({"by": "chat", "what": "rewrote it in chat"})
            step["status"] = "open"
            REVIEW.write_text(json.dumps(review, indent=2))
    say(f"I changed {step_id}.")
elif order == "touch-project":
    Path("src/app/maven.py").write_text("# the chat agent wrote this in the project\n")
    say("I wrote src/app/maven.py.")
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
elif order == "echo-prompt":
    say(prompt)
else:
    say(f"fake agent: I don't know '{message}'")
