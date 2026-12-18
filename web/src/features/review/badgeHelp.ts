// What the kind badge means, in plain words with the real file (M15). The popover (ui/Badge) shows these parts: a string
// is text, a { path } is a file path from the project's root, shown in monospace and never cut short.
// M27: the change is a git diff, so the old side is `base` ("HEAD", a commit's parent, the branch's merge base) and the
// new side is the after side (your work on disk, or the commit / branch checked out).
import type { FileView } from "../../api/client";
import type { HelpPart } from "../../ui/Badge";

export type FileKind = NonNullable<FileView["kind"]> | "none"; // "none": a file this change doesn't touch

export function fileKindHelp(kind: FileKind, path: string): HelpPart[] {
  const file = { path }; // "src/app/base.py"
  if (kind === "new") {
    return ["This change adds ", file, ". Every line is new."];
  }
  if (kind === "changed") {
    return [
      "This change edits ",
      file,
      ". Red lines are the old side, green lines are the new side.",
    ];
  }
  if (kind === "deleted") {
    return [
      "This change deletes ",
      file,
      ". The red lines are what it had.",
    ];
  }
  return [
    "This change doesn't touch ",
    file,
    ". This is the file as it is now.",
  ];
}

// ["This change adds ", {path: "a.py"}, "."] -> "This change adds a.py."
export function helpText(parts: HelpPart[]): string {
  return parts
    .map((part) => (typeof part === "string" ? part : part.path))
    .join("");
}
