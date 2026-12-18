// Server-sent events from a POST body (M34): EventSource can only GET, so the chat reads its answer's stream itself.
// "event: text\ndata: {"text": "Hel"}\n\n" -> {name: "text", data: {text: "Hel"}}.

export type SseEvent = {
  name: string; // "text" | "done" | "error"
  data: unknown; // JSON.parse of the data line: {text: "Hel"}
};

// The events whole in `buffer` (what came so far), and the part of the next one, kept for the next chunk.
export function takeEvents(buffer: string): {
  events: SseEvent[];
  rest: string;
} {
  const blocks = buffer.split("\n\n");
  const rest = blocks.pop() ?? ""; // after the last blank line: an event still coming
  const events: SseEvent[] = [];
  for (const block of blocks) {
    let name = "message";
    let data = "";
    for (const line of block.split("\n")) {
      if (line.startsWith("event: ")) {
        name = line.slice("event: ".length);
      }
      if (line.startsWith("data: ")) {
        data += line.slice("data: ".length);
      }
    }
    events.push({ name, data: data === "" ? {} : JSON.parse(data) });
  }
  return { events, rest };
}
