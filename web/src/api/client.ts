// The only way the page calls the server: openapi-fetch typed by schema.d.ts, which `just gen-types` makes from
// FastAPI's OpenAPI (PLAN 2.6). Never hand-write a type the schema has.
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";
import { takeEvents } from "./sse";

export const api = createClient<paths>({ baseUrl: "" });

export type ReviewView = components["schemas"]["ReviewView"];
export type FileCard = components["schemas"]["FileCard"]; // one changed file: {path: "src/app/maven.py", kind: "changed", added: 3, removed: 1}
export type RunResult = components["schemas"]["RunResult"];
export type RunLive = components["schemas"]["RunLive"]; // M37: {command: ["cargo", "test"], started_at: "…", lines: […]}
export type InstallOffer = components["schemas"]["InstallOffer"]; // M36: {label: "Install cargo", command: "curl … | sh", …}
export type ChatTurn = components["schemas"]["ChatTurn"];
export type ChatAttachment = components["schemas"]["ChatAttachment"];
export type ChatSettings = components["schemas"]["ChatSettingsView"];
export type ChatSettingsBody = components["schemas"]["ChatSettingsBody"]; // M34: {agent, kind, command, model, prompt}
export type AgentChoice = components["schemas"]["AgentChoice"]; // M34: {name: "gemini", label: "Gemini CLI", found: true, …}
export type FilesView = components["schemas"]["FilesView"];
export type FileEntry = components["schemas"]["FileEntry"];
export type FileView = components["schemas"]["FileView"];
export type DiffLine = components["schemas"]["DiffLine"];
export type LineNote = components["schemas"]["LineNoteView"];
export type Flow = components["schemas"]["Flow"];
export type FlowBox = components["schemas"]["FlowBox"];
export type FlowArrow = components["schemas"]["FlowArrow"];
export type QuestionView = components["schemas"]["QuestionView"];
export type AnswerView = components["schemas"]["AnswerView"];
export type FileChange = components["schemas"]["FileChange"]; // one file changed outside the page (M26)
export type ChangesView = components["schemas"]["ChangesView"];
export type AnswerBody = components["schemas"]["AnswerBody"]; // {picked: [1]}, or {order: [2, 0, 1]} for a workflow
export type NotesJob = components["schemas"]["NotesJob"]; // the agent writing notes (M29): {running, lines, error}
export type PicksView = components["schemas"]["PicksView"]; // the change picker (M28): {picks: [{id: "005", label: "005 · Add later"}], current: "005"}

// Every error answer is RFC 9457 problem+json: {"title": "Conflict", "status": 409, "detail": "..."}.
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }
}

// The message to show for a failed call: the server's `detail`, or the HTTP status when the body has none.
export function toApiError(error: unknown, response: Response): ApiError {
  if (
    typeof error === "object" &&
    error !== null &&
    "detail" in error &&
    typeof error.detail === "string"
  ) {
    return new ApiError(response.status, error.detail);
  }
  return new ApiError(
    response.status,
    `The server answered ${response.status} ${response.statusText}`,
  );
}

// POST /api/run: runs the project's tests; answers when they finish. 409 when a run is going on.
// `folder`: the test setup picked in the run panel (M33): "src-tauri". Left out: the server decides, as before.
export async function postRun(folder?: string): Promise<RunResult> {
  const { data, error, response } = await api.POST("/api/run", {
    body: folder === undefined ? null : { folder },
  });
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// POST /api/chat: the answer streams as server-sent events (M34), so this reads the body itself (openapi-fetch would
// wait for all of it). A refusal (agent not found, no key, old change) is a 409 before any text: thrown as ApiError.
// An `error` event after some text is thrown as an Error with its detail.
export async function postChat(
  message: string,
  attachments: string[],
  onText: (text: string) => void,
): Promise<void> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, attachments }),
  });
  if (!response.ok || response.body === null) {
    throw toApiError(await response.json().catch(() => null), response);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) {
      return;
    }
    const { events, rest } = takeEvents(buffer + value);
    buffer = rest;
    for (const event of events) {
      if (event.name === "text" && hasText(event.data)) {
        onText(event.data.text);
      }
      if (event.name === "error") {
        throw new Error(
          hasDetail(event.data) ? event.data.detail : "The chat agent failed.",
        );
      }
    }
  }
}

function hasText(data: unknown): data is { text: string } {
  return (
    typeof data === "object" &&
    data !== null &&
    "text" in data &&
    typeof data.text === "string"
  );
}

function hasDetail(data: unknown): data is { detail: string } {
  return (
    typeof data === "object" &&
    data !== null &&
    "detail" in data &&
    typeof data.detail === "string"
  );
}

// POST /api/chat/attachments?name=shot.png: a file pasted or dropped in the chat, as raw bytes (M16). openapi-fetch
// would send the File as JSON, so this one calls fetch itself; the answer's type still comes from the schema.
export async function postAttachment(file: File): Promise<ChatAttachment> {
  const name = encodeURIComponent(file.name || "pasted");
  const response = await fetch(`/api/chat/attachments?name=${name}`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: file,
  });
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok || !isAttachment(body)) {
    throw toApiError(body, response);
  }
  return body;
}

function isAttachment(body: unknown): body is ChatAttachment {
  return (
    typeof body === "object" &&
    body !== null &&
    "name" in body &&
    typeof body.name === "string" &&
    "path" in body &&
    typeof body.path === "string"
  );
}

export async function deleteChatHistory(): Promise<void> {
  const { error, response } = await api.DELETE("/api/chat/history");
  if (!response.ok) {
    throw toApiError(error, response);
  }
}

export async function putChatSettings(
  body: ChatSettingsBody,
): Promise<ChatSettings> {
  const { data, error, response } = await api.PUT("/api/settings/chat", {
    body,
  });
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// PUT /api/pick (M28): show another choice of the picker. 404 when it is gone (a dropped photo).
export async function putPick(id: string): Promise<PicksView> {
  const { data, error, response } = await api.PUT("/api/pick", {
    body: { id },
  });
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// POST /api/notes (M29): the agent starts writing notes; answers at once (202). 409 when a job runs already.
export async function postNotes(): Promise<NotesJob> {
  const { data, error, response } = await api.POST("/api/notes");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// DELETE /api/notes (M29): stop the job.
export async function deleteNotes(): Promise<NotesJob> {
  const { data, error, response } = await api.DELETE("/api/notes");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// POST /api/questions/{n}/answer (M18): the server checks picked choices or a workflow's order at once. 404 and 422
// come back as ApiError.
export async function postAnswer(
  n: number,
  body: AnswerBody,
): Promise<AnswerView> {
  const { data, error, response } = await api.POST(
    "/api/questions/{n}/answer",
    {
      params: { path: { n } },
      body,
    },
  );
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}
