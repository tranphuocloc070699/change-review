// The popover text of each badge (M15): plain words, real paths from the project's root.
import { describe, expect, it } from "vitest";
import {
  fileKindHelp,
  helpText,
  stepDecisionHelp,
  stepStateHelp,
  testDecisionHelp,
} from "./badgeHelp";

const BASE = {
  file: "src/app/base.py",
  ai_file: "docs/project-files/src/app/base.py",
  code: "x = 1\n",
};
const TEST = {
  name: "test_saves",
  file: "tests/test_maven.py",
};

describe("stepStateHelp", () => {
  it("explains each state", () => {
    expect(helpText(stepStateHelp({ ...BASE, state: "missing" }))).toBe(
      "Your project has no src/app/base.py yet. The AI's copy is docs/project-files/src/app/base.py. Accept copies it in.",
    );
    expect(helpText(stepStateHelp({ ...BASE, state: "different" }))).toBe(
      "Your project's src/app/base.py is not the same as the AI's copy docs/project-files/src/app/base.py.",
    );
    expect(helpText(stepStateHelp({ ...BASE, state: "same" }))).toBe(
      "Your project's src/app/base.py is identical to the AI's copy docs/project-files/src/app/base.py.",
    );
  });

  it("says when the AI's copy is missing", () => {
    const parts = stepStateHelp({ ...BASE, state: "different", code: null });

    expect(helpText(parts)).toBe(
      "Your project has src/app/base.py, but the AI's copy docs/project-files/src/app/base.py is missing.",
    );
  });

  it("marks the paths", () => {
    const parts = stepStateHelp({ ...BASE, state: "same" });

    const paths = parts.filter((part) => typeof part !== "string");

    expect(paths).toEqual([
      { path: "src/app/base.py" },
      { path: "docs/project-files/src/app/base.py" },
    ]);
  });
});

describe("stepDecisionHelp", () => {
  it("explains each decision, nothing while open", () => {
    expect(
      helpText(stepDecisionHelp({ ...BASE, status: "accepted" }) ?? []),
    ).toBe(
      "You accepted this step. docs/project-files/src/app/base.py was copied to your project as src/app/base.py.",
    );
    expect(helpText(stepDecisionHelp({ ...BASE, status: "typed" }) ?? [])).toBe(
      "You typed this change into src/app/base.py yourself. Nothing was copied from docs/project-files/src/app/base.py.",
    );
    expect(
      helpText(stepDecisionHelp({ ...BASE, status: "rejected" }) ?? []),
    ).toBe("You rejected this step. src/app/base.py was left as it is.");
    expect(stepDecisionHelp({ ...BASE, status: "open" })).toBeNull();
  });
});

describe("testDecisionHelp", () => {
  it("names the test and its file", () => {
    expect(
      helpText(testDecisionHelp({ ...TEST, status: "accepted" }) ?? []),
    ).toBe(
      "You accepted this test. test_saves was added to your tests/test_maven.py with the ai_generated mark.",
    );
    expect(
      helpText(testDecisionHelp({ ...TEST, status: "rejected" }) ?? []),
    ).toBe(
      "You rejected this test. test_saves was not written to tests/test_maven.py.",
    );
    expect(testDecisionHelp({ ...TEST, status: "open" })).toBeNull();
  });
});

describe("fileKindHelp", () => {
  it("explains each kind", () => {
    expect(helpText(fileKindHelp("new", BASE.file, BASE.ai_file))).toBe(
      "Your project has no src/app/base.py yet. This change adds it, and the lines come from the AI's copy docs/project-files/src/app/base.py.",
    );
    expect(helpText(fileKindHelp("changed", BASE.file, BASE.ai_file))).toBe(
      "This change edits your src/app/base.py. Red lines are from your last commit, and green lines are from the AI's copy docs/project-files/src/app/base.py.",
    );
    expect(helpText(fileKindHelp("none", "src/app/cli.py", undefined))).toBe(
      "No step or test in this change touches src/app/cli.py. This is the file as it is in your project.",
    );
  });
});
