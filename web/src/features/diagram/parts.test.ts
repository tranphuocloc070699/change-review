import { describe, expect, it } from "vitest";
import { OTHER, partOfFile, partsOf } from "./parts";

function q(n: number, feature: string | null, file = "src/a.py") {
  return { n, feature, file };
}

describe("partsOf", () => {
  it("is null when no question has a feature", () => {
    expect(partsOf([q(1, null), q(2, null)])).toBeNull();
  });

  it("keeps the order features first come in", () => {
    const parts = partsOf([q(1, "B"), q(2, "A"), q(3, "B")]);

    expect(parts?.map((part) => part.feature)).toEqual(["B", "A"]);
    expect(parts?.[0]?.questions.map((one) => one.n)).toEqual([1, 3]);
  });

  it("puts questions with no feature in a last part Other", () => {
    const parts = partsOf([q(1, null), q(2, "A")]);

    expect(parts?.map((part) => part.feature)).toEqual(["A", OTHER]);
    expect(parts?.[1]?.questions.map((one) => one.n)).toEqual([1]);
  });
});

describe("partOfFile", () => {
  it("finds the first part that asks about a file", () => {
    const parts =
      partsOf([q(1, "A", "a.py"), q(2, "B", "b.py"), q(3, "C", "b.py")]) ?? [];

    expect(partOfFile(parts, "b.py")).toBe(1);
    expect(partOfFile(parts, "c.py")).toBe(-1);
  });
});
