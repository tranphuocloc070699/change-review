// W38.1: where the boxes of a flow go (M38).
import { describe, expect, it } from "vitest";
import { flowLayout, rankBoxes } from "./flowLayout";

const step = (id: string) => ({ id, kind: "step" as const });

describe("flowLayout", () => {
  it("makes a box with a purpose taller, so its note fits (M39)", () => {
    const placed = flowLayout(
      [step("a"), { ...step("b"), purpose: "plugs Maven in" }],
      [{ from: "a", to: "b" }],
    );

    expect(placed.get("b")?.height).toBe((placed.get("a")?.height ?? 0) + 20);
  });

  it("puts a chain one box per row, top to bottom", () => {
    const placed = flowLayout(
      [step("a"), step("b"), step("c")],
      [
        { from: "a", to: "b" },
        { from: "b", to: "c" },
      ],
    );

    const ys = ["a", "b", "c"].map((id) => placed.get(id)?.y ?? -1);
    expect(ys[0]).toBeLessThan(ys[1] ?? 0);
    expect(ys[1]).toBeLessThan(ys[2] ?? 0);
    expect(placed.get("a")?.x).toBe(placed.get("c")?.x);
  });

  it("puts both arrows of a decision in the next row, in the flow's order", () => {
    const placed = flowLayout(
      [{ id: "ask", kind: "decision" }, step("no"), step("yes")],
      [
        { from: "ask", to: "no" },
        { from: "ask", to: "yes" },
      ],
    );

    expect(placed.get("no")?.y).toBe(placed.get("yes")?.y);
    expect(placed.get("no")?.x ?? 0).toBeLessThan(placed.get("yes")?.x ?? 0);
    expect(placed.get("ask")?.height).toBeGreaterThan(
      placed.get("no")?.height ?? 0,
    );
  });

  it("ranks by the longest path, and a loop ends", () => {
    const ranks = rankBoxes(
      ["a", "b", "c"],
      [
        { from: "a", to: "b" },
        { from: "b", to: "c" },
        { from: "a", to: "c" },
        { from: "c", to: "a" },
      ],
    );

    expect(Object.fromEntries(ranks)).toEqual({ a: 0, b: 1, c: 2 });
  });

  it("puts a box under the branch that leads to it", () => {
    const placed = flowLayout(
      [{ id: "ask", kind: "decision" }, step("no"), step("yes"), step("after")],
      [
        { from: "ask", to: "no" },
        { from: "ask", to: "yes" },
        { from: "yes", to: "after" },
      ],
    );

    expect(placed.get("after")?.x).toBe(placed.get("yes")?.x);
  });

  it("puts a box no arrow touches in the top row", () => {
    const placed = flowLayout([step("a"), step("alone")], []);

    expect(placed.get("alone")?.y).toBe(0);
  });
});
