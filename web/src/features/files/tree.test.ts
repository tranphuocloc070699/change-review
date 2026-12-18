// treeRows: folders first, closed by default; "Changed only" keeps the change's files with their folders open.
import { describe, expect, it } from "vitest";
import type { FileEntry } from "../../api/client";
import { dropOrder, treeRows } from "./tree";

const FILES: FileEntry[] = [
  { path: "README.md", kind: null },
  { path: "src/app/maven.py", kind: "changed" },
  { path: "src/app/util.py", kind: null },
  { path: "tests/test_maven.py", kind: "new" },
  { path: "docs/guide.md", kind: null },
];

function names(rows: ReturnType<typeof treeRows>): string[] {
  return rows.map((row) => `${"  ".repeat(row.depth)}${row.name}`);
}

describe("treeRows", () => {
  it("shows the top level, folders first, all closed", () => {
    const rows = treeRows(FILES, {}, false);

    expect(names(rows)).toEqual(["docs", "src", "tests", "README.md"]);
    expect(rows[1]?.hidesChanges).toBe(true); // src holds a changed file
    expect(rows[0]?.hidesChanges).toBe(false);
  });

  it("opens a folder you opened", () => {
    const rows = treeRows(FILES, { src: true, "src/app": true }, false);

    expect(names(rows)).toEqual([
      "docs",
      "src",
      "  app",
      "    maven.py",
      "    util.py",
      "tests",
      "README.md",
    ]);
  });

  it("keeps only the change with Changed only, folders open", () => {
    const rows = treeRows(FILES, {}, true);

    expect(names(rows)).toEqual(["src", "  app", "    maven.py", "tests", "  test_maven.py"]);
    expect(rows[2]?.kind).toBe("changed");
  });

  it("lets you close a folder in Changed only", () => {
    const rows = treeRows(FILES, { src: false }, true);

    expect(names(rows)).toEqual(["src", "tests", "  test_maven.py"]);
  });

  it("keeps a deleted file in Changed only, so you can open what it had", () => {
    const rows = treeRows(
      [...FILES, { path: "src/app/old.py", kind: "deleted" }],
      {},
      true,
    );

    expect(names(rows)).toEqual([
      "src",
      "  app",
      "    maven.py",
      "    old.py",
      "tests",
      "  test_maven.py",
    ]);
    expect(rows[3]?.kind).toBe("deleted");
  });
});

// M14: the rows of a folder you just opened drop in one after another; every other row has no wait.
describe("dropOrder", () => {
  it("counts the opened folder's rows from 0", () => {
    const rows = treeRows(FILES, { src: true, "src/app": true }, false);

    // docs, src, app, maven.py, util.py, tests, README.md
    expect(dropOrder(rows, "src")).toEqual([0, 0, 0, 1, 2, 0, 0]);
  });

  it("gives every row 0 when no folder was just opened", () => {
    const rows = treeRows(FILES, { src: true }, false);

    expect(dropOrder(rows, null)).toEqual([0, 0, 0, 0, 0]); // docs, src, app, tests, README.md
  });

  it("stops at 10, so a big folder does not wait long", () => {
    const many: FileEntry[] = [];
    for (let n = 10; n < 30; n++) {
      many.push({ path: `big/f${n}.py`, kind: null });
    }
    const rows = treeRows(many, { big: true }, false);

    const order = dropOrder(rows, "big");

    expect(order[1]).toBe(0);
    expect(order[11]).toBe(10);
    expect(order[20]).toBe(10);
  });
});
