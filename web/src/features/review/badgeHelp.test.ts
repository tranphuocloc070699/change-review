// The popover text of the kind badge (M15, M27): plain words, the real path from the project's root.
import { describe, expect, it } from "vitest";
import { fileKindHelp, helpText } from "./badgeHelp";

const PATH = "src/app/base.py";

describe("fileKindHelp", () => {
  it("explains each kind", () => {
    expect(helpText(fileKindHelp("new", PATH))).toBe(
      "This change adds src/app/base.py. Every line is new.",
    );
    expect(helpText(fileKindHelp("changed", PATH))).toBe(
      "This change edits src/app/base.py. Red lines are the old side, green lines are the new side.",
    );
    expect(helpText(fileKindHelp("deleted", PATH))).toBe(
      "This change deletes src/app/base.py. The red lines are what it had.",
    );
    expect(helpText(fileKindHelp("none", "src/app/cli.py"))).toBe(
      "This change doesn't touch src/app/cli.py. This is the file as it is now.",
    );
  });

  it("marks the path", () => {
    const parts = fileKindHelp("changed", PATH);

    const paths = parts.filter((part) => typeof part !== "string");

    expect(paths).toEqual([{ path: PATH }]);
  });
});
