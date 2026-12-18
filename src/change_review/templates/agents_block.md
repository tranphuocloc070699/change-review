## Changes are explained for change-review

- Edit the project's files as usual. The person reviews what you changed with `change-review open`, which reads
  `git diff`, so don't commit unless they ask.
- For every change, write `changes/NNN-short-name.review.json` in the notes folder (`notes_dir` in
  change-review.toml, default `docs/project-files/changes/`), with the next free number: the title, the questions
  and the line notes. Shape: `change-review schema`. You may also write `NNN-short-name.md` next to it, for the human.
- Before you say a change is ready, run `change-review check NNN` and fix every error.
- Before you write a review file, read @CHANGE_REVIEW.md: how to write questions and line notes. It is part of these
  rules.
