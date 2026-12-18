// W34.1: the pace of the answer, with a fake clock (16 ms frames).
import { describe, expect, it } from "vitest";
import { nextShown } from "./pace";

const FRAME = 16;

describe("nextShown", () => {
  it("shows a burst of 300 over many frames, more each frame, never all in the first", () => {
    let shown = 0;
    const steps: number[] = [];
    while (shown < 300) {
      const next = nextShown(shown, 300, FRAME);
      steps.push(next);
      expect(next).toBeGreaterThan(shown);
      shown = next;
    }

    expect(steps[0]).toBeLessThan(300);
    expect(steps.length).toBeGreaterThan(6); // 100 ms of frames do not show it all
    expect(steps.length * FRAME).toBeLessThan(1500); // and it catches up in well under 2 s
  });

  it("keeps a slow trickle moving", () => {
    expect(nextShown(0, 3, FRAME)).toBe(2);
    expect(nextShown(2, 3, FRAME)).toBe(3);
  });

  it("shows nothing new when all is shown", () => {
    expect(nextShown(300, 300, FRAME)).toBe(300);
  });
});
