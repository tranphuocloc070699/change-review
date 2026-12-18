# change-review: how to write a change

Made by `change-review init`, which writes it again each time: don't edit it, your edits would be lost.
The short rules are in the change-review block of AGENTS.md.

## Questions and line notes

In the change's review.json, write `title`, `questions` and `line_notes` (shape: `change-review schema`). The person
who reviews the change answers the questions to check they understand it, by picking choices or by putting steps in
order; nobody types an answer. Line numbers are the lines of the file after your change. Write questions and notes
only on files you changed: the page shows the changed files only.

The questions teach the change: after them, the person can say what it does and why, without reading the diff first.
They count by feature, not by file.

Parts: one per feature.
- Split the change into the features a user would name ("Tray menu opens Settings", "Settings saved to disk").
  Give every question its feature in `feature`, word for word the same in each question of that feature, and keep
  the questions of one feature next to each other. The page shows one part at a time.
- Each part, in this order: 1 `goal` question ("What can you do now that you couldn't before?") → 1 flow question
  (a `workflow`: the steps from the user's click to the result) → 2-6 technical questions (`trace`, `why`,
  `language`, `system_design`) → risk (`what_if`, `test`). More technical questions when the feature changed more
  logic. A part has at most 8 questions (`check` fails a part with more). A tiny change (one feature, 1-2 files): 3-4
  questions in all.
- Example: 15 changed files, 2 features → 1 + 1 + 3 for each feature = 10 questions in 2 parts.
- Every changed file with logic is the `file` of at least one question of its feature (`check` warns about one with
  none); one `workflow` question may cover several files.
- 4 features or more in one change: `check` warns; split the change if you can.

`takeaway`: one sentence per question that the person keeps once they answered, starting with "So:": "So: the tray
menu calls show_settings for the Settings item." The page shows it under the question after an answer, and lists a
part's takeaways in order when the part is done, so together they tell what the feature does.

Kinds:
- For each file with logic: 2-3 questions, one of each kind that fits:
  - `trace`: give a concrete input and ask for the exact result ("A folder has ATest.java and BTest.java. What
    does list_tests() return?").
  - `why`: ask the reason behind one decision in this code, where a wrong reason is easy to believe.
  - `what_if`: change exactly one line or value and ask what breaks or changes.
- For each test file: 1 `test` question: what change in the code would make this test fail.
- No questions for files without logic (config, a file that only imports).
- `language`: 1-2 questions about syntax or a library feature this change uses that a developer with 3-5 years of
  experience may not know well (a fixture, a decorator, pathlib's /). Ask how it works here, not a definition.
- `system_design`: 0-1. Only if the change adds or moves a boundary, state, a cache, a queue, a retry, I/O, or
  something that grows with input size. Ask about a trade-off in this change. If nothing fits, write none.

Every question:
- can be answered only by reading this change's code, not from general knowledge alone;
- has one clear expected answer (`answer`), 1-2 sentences;
- points to the lines that hold the answer (`lines: [first, last]`, they must exist in the file);
- has `common_mistake`: the wrong answer people often give, and the thinking behind it;
- uses plain English (CEFR B1-B2), short sentences; technical terms stay.

Every question has `choices` or `workflow`, never both (`check` fails a question with neither).

Choices: most questions.
- 3-4 short choices (2-6 allowed); `correct` holds their places, from 0: `[1]`.
- `pick: "one"` (radio buttons, exactly one correct) or `pick: "many"` (checkboxes, "pick all that are true").
- Every wrong choice is a mistake someone would really make; `common_mistake` is the most likely one and why.
- Keep the right choice in a different place each time, and about as long as the others.

Workflow ("put the steps in order"): 1-2 per change, for a flow that runs in steps (a function's steps, a request
from the page to the file it writes).
- `workflow`: 3-8 steps, in the right order; the page shuffles them and the person moves them back into order.
- Each step is a short action that names its line or function ("Walk src/test/java for *Test.java (line 12)"),
  and no two steps have the same text.
- Ask "Put the steps of ... in the order they run."; `common_mistake` is the order people often get wrong.

`line_notes`: `{file, line, note}`, at most one per line. The page shows a dot on the line; the note opens on hover.
- Write for a reader with about 1 year of experience: on every line with syntax, a library call or a trick they may
  not know yet, even if it looks basic to you.
- Name the syntax in `**bold**`, say what it does on this line with its real values, then why it's there if that's
  not clear. Plain words, no jargon without a short meaning.
- 1-3 sentences; `**bold**` and `code` are fine.
- Never on a blank line.

Then `change-review check NNN` must pass.
