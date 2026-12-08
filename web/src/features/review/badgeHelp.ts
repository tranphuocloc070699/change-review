// What each badge means, in plain words with the real files (M15). The popover (ui/Badge) shows these parts: a string
// is text, a { path } is a file path from the project's root, shown in monospace and never cut short.
import type { StepView, TestView } from "../../api/client";
import type { HelpPart } from "../../ui/Badge";

type StepFacts = Pick<StepView, "file" | "ai_file" | "code">;
type FileKind = "new" | "changed" | "none";

// The step's state (adapters/workspace.py: step_state). code null = the AI's copy is missing.
export function stepStateHelp(
  step: StepFacts & Pick<StepView, "state">,
): HelpPart[] {
  const mine = { path: step.file }; // "src/app/base.py"
  const ai = { path: step.ai_file }; // "docs/project-files/src/app/base.py"
  if (step.state === "missing") {
    return [
      "Your project has no ",
      mine,
      " yet. The AI's copy is ",
      ai,
      ". Accept copies it in.",
    ];
  }
  if (step.state === "same") {
    return [
      "Your project's ",
      mine,
      " is identical to the AI's copy ",
      ai,
      ".",
    ];
  }
  if (step.code === null) {
    return [
      "Your project has ",
      mine,
      ", but the AI's copy ",
      ai,
      " is missing.",
    ];
  }
  return [
    "Your project's ",
    mine,
    " is not the same as the AI's copy ",
    ai,
    ".",
  ];
}

// The decision pill of a step; null while it is open (no pill).
export function stepDecisionHelp(
  step: StepFacts & Pick<StepView, "status">,
): HelpPart[] | null {
  const mine = { path: step.file };
  const ai = { path: step.ai_file };
  if (step.status === "accepted") {
    return [
      "You accepted this step. ",
      ai,
      " was copied to your project as ",
      mine,
      ".",
    ];
  }
  if (step.status === "typed") {
    return [
      "You typed this change into ",
      mine,
      " yourself. Nothing was copied from ",
      ai,
      ".",
    ];
  }
  if (step.status === "rejected") {
    return ["You rejected this step. ", mine, " was left as it is."];
  }
  return null;
}

// A test's Accept merges one function into the project's test file, it doesn't copy the file.
export function testDecisionHelp(
  test: Pick<TestView, "name" | "file" | "status">,
): HelpPart[] | null {
  const mine = { path: test.file }; // "tests/test_maven.py"
  if (test.status === "accepted") {
    return [
      `You accepted this test. ${test.name} was added to your `,
      mine,
      " with the ai_generated mark.",
    ];
  }
  if (test.status === "rejected") {
    return [
      `You rejected this test. ${test.name} was not written to `,
      mine,
      ".",
    ];
  }
  return null;
}

// The file view's kind pill. The diff's old side is the last commit (actions/files.py step 2).
export function fileKindHelp(
  kind: FileKind,
  path: string,
  aiFile: string | undefined, // undefined only for "none": no step or test points at the file
): HelpPart[] {
  const mine = { path };
  const ai = { path: aiFile ?? "" };
  if (kind === "new") {
    return [
      "Your project has no ",
      mine,
      " yet. This change adds it, and the lines come from the AI's copy ",
      ai,
      ".",
    ];
  }
  if (kind === "changed") {
    return [
      "This change edits your ",
      mine,
      ". Red lines are from your last commit, and green lines are from the AI's copy ",
      ai,
      ".",
    ];
  }
  return [
    "No step or test in this change touches ",
    mine,
    ". This is the file as it is in your project.",
  ];
}

// ["Your project's ", {path: "a.py"}, "."] -> "Your project's a.py."
export function helpText(parts: HelpPart[]): string {
  return parts
    .map((part) => (typeof part === "string" ? part : part.path))
    .join("");
}
