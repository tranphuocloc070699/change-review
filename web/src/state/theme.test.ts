// resolveTheme: "system" follows the system; a pinned choice wins over it. crossFades: when a switch fades (M14).
import { describe, expect, it } from "vitest";
import { crossFades, resolveTheme } from "./theme";

describe("resolveTheme", () => {
  it("follows the system for 'system'", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
  });

  it("keeps a pinned choice whatever the system says", () => {
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });
});

describe("crossFades", () => {
  it("fades when the browser can and motion is welcome", () => {
    expect(crossFades(false, true)).toBe(true);
  });

  it("never fades with reduced motion or without View Transitions", () => {
    expect(crossFades(true, true)).toBe(false);
    expect(crossFades(false, false)).toBe(false);
  });
});
