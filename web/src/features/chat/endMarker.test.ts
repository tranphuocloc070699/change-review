import { describe, expect, it } from "vitest";
import { findEnd, withEndMarker } from "./endMarker";

describe("withEndMarker", () => {
  it("adds the echo of the exit code after the command", () => {
    expect(withEndMarker("brew install go")).toBe(
      'brew install go; echo "[change-review] exit $?"',
    );
  });
});

describe("findEnd", () => {
  it("finds the code in the printed line, not in the typed one", () => {
    const typed = withEndMarker("brew install go");
    expect(findEnd(`${typed}\r\n`).code).toBeNull();
    expect(findEnd(`${typed}\r\n…\r\n[change-review] exit 1\r\n`).code).toBe(1);
  });

  it("finds a marker split across two chunks", () => {
    const first = findEnd("done\r\n[change-rev");
    expect(first.code).toBeNull();
    expect(findEnd(`${first.rest}iew] exit 0\r\n`).code).toBe(0);
  });

  it("keeps only what comes after the marker", () => {
    expect(findEnd("[change-review] exit 0\r\n$ ").rest).toBe("\r\n$ ");
  });
});
