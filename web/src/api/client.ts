// The only way the page calls the server: openapi-fetch typed by schema.d.ts, which `just gen-types` makes from
// FastAPI's OpenAPI (PLAN 2.6). Never hand-write a type the schema has.
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export const api = createClient<paths>({ baseUrl: "" });

export type ReviewView = components["schemas"]["ReviewView"];
export type StepView = components["schemas"]["StepView"];
export type TestView = components["schemas"]["TestView"];
export type MoveTestAnswer = components["schemas"]["MoveTestAnswer"];
export type RunResult = components["schemas"]["RunResult"];
export type ChatTurn = components["schemas"]["ChatTurn"];
export type ChatSettings = components["schemas"]["ChatSettingsView"];
export type FilesView = components["schemas"]["FilesView"];
export type FileEntry = components["schemas"]["FileEntry"];
export type FileView = components["schemas"]["FileView"];
export type DiffLine = components["schemas"]["DiffLine"];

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

export type Move = "accept" | "typed" | "reject" | "reopen";

// POST /api/steps/{id}/{move} with the version the page has (If-Match). The answer is the new view.
export async function postStepMove(
  id: string,
  move: Move,
  version: string,
  reason?: string,
): Promise<ReviewView> {
  const { data, error, response } = await api.POST(
    "/api/steps/{step_id}/{move}",
    {
      params: {
        path: { step_id: id, move },
        header: { "if-match": `"${version}"` },
      },
      body: { reason: reason ?? null },
    },
  );
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// POST /api/tests/{name}/{move}: same as a step, and the answer also has the notes of the merge.
export async function postTestMove(
  name: string,
  move: Move,
  version: string,
  reason?: string,
): Promise<MoveTestAnswer> {
  const { data, error, response } = await api.POST("/api/tests/{name}/{move}", {
    params: { path: { name, move }, header: { "if-match": `"${version}"` } },
    body: { reason: reason ?? null },
  });
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// POST /api/run: runs the project's tests; answers when they finish. 409 when a run is going on.
export async function postRun(): Promise<RunResult> {
  const { data, error, response } = await api.POST("/api/run");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// POST /api/done: the report for the terminal agent. 409 while a step or a test is open.
export async function postDone(): Promise<string> {
  const { data, error, response } = await api.POST("/api/done");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data.report;
}

// POST /api/reopen: back to the cards. 409 in wait mode (the agent has the report already).
export async function postReopen(): Promise<void> {
  const { error, response } = await api.POST("/api/reopen");
  if (!response.ok) {
    throw toApiError(error, response);
  }
}

// POST /api/chat: the answer streams as plain text, so this reads the body itself (openapi-fetch would wait for all of
// it). A refusal (agent not found, old change) is a 409 before any text: thrown as ApiError.
export async function postChat(
  message: string,
  stepId: string | null,
  onText: (text: string) => void,
): Promise<void> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, step_id: stepId }),
  });
  if (!response.ok || response.body === null) {
    throw toApiError(await response.json().catch(() => null), response);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) {
      return;
    }
    onText(value);
  }
}

export async function deleteChatHistory(): Promise<void> {
  const { error, response } = await api.DELETE("/api/chat/history");
  if (!response.ok) {
    throw toApiError(error, response);
  }
}

export async function putChatSettings(body: {
  agent: string;
  command: string[];
  prompt: string;
}): Promise<ChatSettings> {
  const { data, error, response } = await api.PUT("/api/settings/chat", {
    body,
  });
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}
