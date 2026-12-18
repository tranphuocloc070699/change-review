// The notice's words: one file names it and its kind, several give a count; times are local HH:MM:SS.
import { describe, expect, it } from "vitest";
import type { FileChange } from "../../api/client";
import { clockTime, newestBurst, noticeText } from "./changeText";

// 10:42:15 in the machine's own time zone, whatever it is.
const AT = new Date(2026, 11, 11, 10, 42, 15).toISOString();

function change(
  id: number,
  path: string,
  kind: FileChange["kind"],
): FileChange {
  return { id, time: AT, path, kind };
}

describe("clockTime", () => {
  it("shows local hours, minutes and seconds, two digits each", () => {
    expect(clockTime(AT)).toBe("10:42:15");
    expect(clockTime(new Date(2026, 0, 2, 3, 4, 5).toISOString())).toBe(
      "03:04:05",
    );
  });
});

describe("noticeText", () => {
  it("names one file and its kind", () => {
    expect(noticeText([change(1, "src/app/maven.py", "file")])).toBe(
      "Updated 10:42:15 · maven.py (your file)",
    );
    expect(
      noticeText([change(1, "docs/changes/005-x.review.json", "review")]),
    ).toBe("Updated 10:42:15 · 005-x.review.json (review)");
  });

  it("says which photo was taken (M28)", () => {
    expect(noticeText([change(1, "004", "photo")])).toBe(
      "Updated 10:42:15 · photo 004 taken",
    );
  });

  it("counts several files", () => {
    const burst = [
      change(2, "a.py", "file"),
      change(2, "b.py", "review"),
      change(2, "c.py", "file"),
    ];
    expect(noticeText(burst)).toBe("Updated 10:42:15 · 3 files");
  });

  it("is empty with nothing", () => {
    expect(noticeText([])).toBe("");
  });
});

describe("newestBurst", () => {
  it("keeps the changes of the newest burst only", () => {
    const list = [
      change(3, "a.py", "file"),
      change(3, "b.py", "file"),
      change(2, "c.py", "review"),
    ];
    expect(newestBurst(list).map((item) => item.path)).toEqual([
      "a.py",
      "b.py",
    ]);
    expect(newestBurst([])).toEqual([]);
  });
});
