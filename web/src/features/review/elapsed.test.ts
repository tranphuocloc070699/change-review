// The run timer (M37, W37.1).
import { describe, expect, it } from "vitest";
import { elapsed, secondsSince } from "./elapsed";

describe("elapsed", () => {
  it("shows minutes and two-digit seconds", () => {
    expect(elapsed(12)).toBe("0:12");
    expect(elapsed(63)).toBe("1:03");
    expect(elapsed(3600)).toBe("60:00");
  });

  it("drops the part of a second", () => {
    expect(elapsed(0.9)).toBe("0:00");
    expect(elapsed(-2)).toBe("0:00");
  });
});

describe("secondsSince", () => {
  it("counts from the start", () => {
    const start = "2026-12-18T03:15:02.000+00:00";
    expect(secondsSince(start, Date.parse(start) + 12_500)).toBe(12.5);
    expect(secondsSince(start, Date.parse(start) - 1000)).toBe(0);
  });
});
