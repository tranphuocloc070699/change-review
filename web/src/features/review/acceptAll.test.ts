// acceptAll stops at the first refusal and leaves the rest alone.
import { describe, expect, it } from "vitest";
import { acceptAll } from "./acceptAll";

describe("acceptAll", () => {
  it("accepts every id in order", async () => {
    const seen: string[] = [];

    const done = await acceptAll(["base", "maven"], async (id) => {
      seen.push(id);
    });

    expect(done).toBe(2);
    expect(seen).toEqual(["base", "maven"]);
  });

  it("stops at the first refusal", async () => {
    const seen: string[] = [];

    const run = acceptAll(["base", "init", "maven"], async (id) => {
      seen.push(id);
      if (id === "init") {
        throw new Error("init differs");
      }
    });

    await expect(run).rejects.toThrow("init differs");
    expect(seen).toEqual(["base", "init"]);
  });
});
