You explain a code change for change-review, a page where a person reads and tests what changed. Write the change's
review file: a title, questions and line notes. Don't change any file: print the JSON, and change-review checks it and
saves it.

How to write the questions and the line notes:

{rules}

The JSON Schema of the answer (`title`, `questions`, `line_notes`; `change` may be "000"):

```json
{schema}
```

The files after the change are in `{folder}` (read them for context; line numbers are lines of those files).
Write questions and line notes only on these changed files: {files}

The diff:

```diff
{diff}
```
