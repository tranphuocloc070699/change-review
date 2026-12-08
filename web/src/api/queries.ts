// Server state lives in TanStack Query, nowhere else (CONVENTIONS). One key per resource, defined here once.
import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import {
  api,
  deleteChatHistory,
  postChat,
  postDone,
  postReopen,
  postRun,
  postStepMove,
  postTestMove,
  putChatSettings,
  toApiError,
  type ChatSettings,
  type ChatTurn,
  type FilesView,
  type FileView,
  type Move,
  type MoveTestAnswer,
  type ReviewView,
} from "./client";

export const reviewKey = ["review"] as const;
export const chatKey = ["chat"] as const;
export const chatSettingsKey = ["chat-settings"] as const;
export const filesKey = ["files"] as const; // the list, and (with the path) one file: ["files", "src/app/maven.py"]

// GET /api/review: the whole review as the page shows it. useEvents refetches it when a file changes on disk.
export function useReview() {
  return useQuery({ queryKey: reviewKey, queryFn: fetchReview });
}

async function fetchReview(): Promise<ReviewView> {
  const { data, error, response } = await api.GET("/api/review");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

export type StepMove = { id: string; move: Move; reason?: string };

// A click on a step card. It sends the version in the cache, and puts the answer (the new view) back in the cache,
// so the next click sends the new version: Accept all works one POST after another (PLAN M4).
export function useMoveStep() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (args: StepMove) => moveStep(queryClient, args),
  });
}

export async function moveStep(
  queryClient: QueryClient,
  { id, move, reason }: StepMove,
): Promise<ReviewView> {
  const version = currentVersion(queryClient);
  const view = await postStepMove(id, move, version, reason);
  queryClient.setQueryData(reviewKey, view);
  // Accept copied a file into the project: the panel's marks and the open diff change with it.
  void queryClient.invalidateQueries({ queryKey: filesKey });
  return view;
}

export type TestMove = { name: string; move: Move; reason?: string };

// A click on a test card: same as a step; the answer's notes ("make_pom is not in ...") go back to the caller.
export function useMoveTest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (args: TestMove) => moveTest(queryClient, args),
  });
}

export async function moveTest(
  queryClient: QueryClient,
  { name, move, reason }: TestMove,
): Promise<MoveTestAnswer> {
  const version = currentVersion(queryClient);
  const answer = await postTestMove(name, move, version, reason);
  queryClient.setQueryData(reviewKey, answer);
  void queryClient.invalidateQueries({ queryKey: filesKey });
  return answer;
}

// Run the project's tests. The result comes back in the view (`last_run`), so refetch it when the run ends.
export async function runTests(queryClient: QueryClient): Promise<void> {
  try {
    await postRun();
  } finally {
    await queryClient.invalidateQueries({ queryKey: reviewKey });
  }
}

// Done: in wait mode the server stops right after it answers, so the answer goes straight into the cache (no refetch).
export async function sendDone(queryClient: QueryClient): Promise<void> {
  const report = await postDone();
  queryClient.setQueryData<ReviewView>(reviewKey, (view) =>
    view === undefined ? view : { ...view, done: true, report },
  );
}

export async function reopenReview(queryClient: QueryClient): Promise<void> {
  await postReopen();
  await queryClient.invalidateQueries({ queryKey: reviewKey });
}

function currentVersion(queryClient: QueryClient): string {
  const view = queryClient.getQueryData<ReviewView>(reviewKey);
  if (view === undefined) {
    throw new Error("The review is not loaded yet.");
  }
  return view.version;
}

// GET /api/chat/history: the turns of this change's chat, kept in .change-review/chat/.
export function useChatHistory() {
  return useQuery({ queryKey: chatKey, queryFn: fetchChatHistory });
}

async function fetchChatHistory(): Promise<ChatTurn[]> {
  const { data, error, response } = await api.GET("/api/chat/history");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// Ask the chat agent. The answer streams into `onText`; at the end the history and the review are fetched again
// (the agent may have edited a step: the card goes back to open).
export async function askChat(
  queryClient: QueryClient,
  message: string,
  stepId: string | null,
  onText: (text: string) => void,
): Promise<void> {
  try {
    await postChat(message, stepId, onText);
  } finally {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: chatKey }),
      queryClient.invalidateQueries({ queryKey: reviewKey }),
    ]);
  }
}

// /clear in the chat.
export async function clearChat(queryClient: QueryClient): Promise<void> {
  await deleteChatHistory();
  queryClient.setQueryData<ChatTurn[]>(chatKey, []);
}

export function useChatSettings(enabled: boolean) {
  return useQuery({
    queryKey: chatSettingsKey,
    queryFn: fetchChatSettings,
    enabled,
  });
}

async function fetchChatSettings(): Promise<ChatSettings> {
  const { data, error, response } = await api.GET("/api/settings/chat");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

export async function saveChatSettings(
  queryClient: QueryClient,
  body: { agent: string; command: string[]; prompt: string },
): Promise<void> {
  queryClient.setQueryData(chatSettingsKey, await putChatSettings(body));
}

// GET /api/files: the project's files for the panel (M12), the ones this change touches marked.
export function useFiles() {
  return useQuery({ queryKey: filesKey, queryFn: fetchFiles });
}

async function fetchFiles(): Promise<FilesView> {
  const { data, error, response } = await api.GET("/api/files");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// GET /api/files/content: one file as rows (a diff for a touched file). Under filesKey, so one invalidate refetches both.
export function useFile(path: string) {
  return useQuery({
    queryKey: [...filesKey, path],
    queryFn: () => fetchFile(path),
  });
}

async function fetchFile(path: string): Promise<FileView> {
  const { data, error, response } = await api.GET("/api/files/content", {
    params: { query: { path } },
  });
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}
