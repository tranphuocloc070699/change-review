## Changes go through change-review

- Never edit project code directly. Write each file at the same path under `docs/project-files/`.
- For every change, write `changes/NNN-short-name.md` (for the human) and `NNN-short-name.review.json`
  (for the tool). Shape: `change-review schema`.
- Leave `last_run` and `done` in a review.json as they are: the review page writes them.
- Before you say a change is ready, run `change-review check NNN` and fix every error.
- When `change-review open NNN --wait` ends, show its report and wait for the user's prompt. Don't redo
  anything on your own.
- When the user says to go on with a change, run `change-review status NNN` first and redo only the
  rejected steps and tests, following each reason. A step with `edits` was changed in the page's chat:
  read the file in project-files again before you touch it.
