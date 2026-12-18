import { describe, expect, it } from "vitest";
import { takeEvents } from "./sse";

describe("takeEvents", () => {
  it("reads whole events and keeps the part still coming", () => {
    const { events, rest } = takeEvents(
      'event: text\ndata: {"text": "Hel"}\n\nevent: text\ndata: {"te',
    );

    expect(events).toEqual([{ name: "text", data: { text: "Hel" } }]);
    expect(rest).toBe('event: text\ndata: {"te');
  });

  it("reads an event with no data as {}", () => {
    expect(takeEvents("event: done\ndata: {}\n\n").events).toEqual([
      { name: "done", data: {} },
    ]);
  });
});
