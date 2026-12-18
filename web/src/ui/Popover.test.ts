// Where a popover sits (round 7, item 8): a line's note opens above its dot, unless the window has no room there.
import { describe, expect, it } from "vitest";
import { placeTip } from "./Popover";

const SIZE = { width: 200, height: 60 };

describe("placeTip", () => {
  it("puts a bottom popover under the trigger", () => {
    const at = { top: 300, bottom: 316, left: 50 };
    expect(placeTip(at, SIZE, "bottom", 1000)).toEqual({ top: 322, left: 50, side: "bottom" });
  });

  it("puts a top popover above the trigger", () => {
    const at = { top: 300, bottom: 316, left: 50 };
    expect(placeTip(at, SIZE, "top", 1000)).toEqual({ top: 234, left: 50, side: "top" });
  });

  it("falls back to below when there is no room above", () => {
    const at = { top: 40, bottom: 56, left: 50 };
    expect(placeTip(at, SIZE, "top", 1000)).toEqual({ top: 62, left: 50, side: "bottom" });
  });

  it("keeps away from the window's right edge", () => {
    const at = { top: 300, bottom: 316, left: 900 };
    expect(placeTip(at, SIZE, "top", 1000).left).toBe(792);
  });
});
