import { describe, expect, it } from "vitest";
import { mapLayout, rankFiles } from "./mapLayout";

const FILES = [
  "src/app/base.py",
  "src/app/maven.py",
  "src/app/__init__.py",
  "tests/test_maven.py",
];
const ARROWS = [
  { from: "src/app/__init__.py", to: "src/app/maven.py" },
  { from: "tests/test_maven.py", to: "src/app/maven.py" },
];

function at(positions: ReturnType<typeof mapLayout>, path: string) {
  const position = positions.get(path);
  if (position === undefined) {
    throw new Error(`no position for ${path}`);
  }
  return position;
}

describe("mapLayout", () => {
  it("puts a file above the file it imports", () => {
    const positions = mapLayout(FILES, ARROWS);

    expect(at(positions, "src/app/__init__.py").y).toBeLessThan(
      at(positions, "src/app/maven.py").y,
    );
    expect(at(positions, "tests/test_maven.py").y).toBe(
      at(positions, "src/app/__init__.py").y,
    );
  });

  it("puts files with no arrows in a last row at the bottom", () => {
    const positions = mapLayout(FILES, ARROWS);

    expect(at(positions, "src/app/base.py").y).toBeGreaterThan(
      at(positions, "src/app/maven.py").y,
    );
  });

  it("keeps map order inside a row", () => {
    const positions = mapLayout(FILES, ARROWS);

    expect(at(positions, "src/app/__init__.py").x).toBeLessThan(
      at(positions, "tests/test_maven.py").x,
    );
  });

  it("ranks a chain 0, 1, 2", () => {
    const ranks = rankFiles(
      ["a", "b", "c"],
      [
        { from: "c", to: "b" },
        { from: "b", to: "a" },
      ],
    );

    expect([ranks.get("a"), ranks.get("b"), ranks.get("c")]).toEqual([0, 1, 2]);
  });

  it("cuts an import cycle at the first edge seen again", () => {
    const ranks = rankFiles(
      ["a", "b"],
      [
        { from: "a", to: "b" },
        { from: "b", to: "a" },
      ],
    );

    expect(ranks.get("b")).toBe(0); // b -> a closes the cycle: cut
    expect(ranks.get("a")).toBe(1);
  });

  it("gives every file a place when there are no arrows", () => {
    const positions = mapLayout(["a", "b"], []);

    expect(positions.size).toBe(2);
    expect(at(positions, "a").y).toBe(at(positions, "b").y);
  });
});
