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
  deleteNotes,
  postAnswer,
  postChat,
  postNotes,
  postRun,
  putChatSettings,
  putPick,
  toApiError,
  type AnswerBody,
  type ChangesView,
  type ChatSettings,
  type ChatSettingsBody,
  type ChatTurn,
  type Flow,
  type FilesView,
  type FileView,
  type NotesJob,
  type PicksView,
  type QuestionView,
  type ReviewView,
  type RunLive,
} from "./client";

export const reviewKey = ["review"] as const;
export const chatKey = ["chat"] as const;
export const chatSettingsKey = ["chat-settings"] as const;
export const filesKey = ["files"] as const; // the list, and (with the path) one file: ["files", "src/app/maven.py"]
export const flowsKey = ["flows"] as const; // the Diagram tab's flow diagrams (M38)
export const questionsKey = ["questions"] as const; // the Diagram tab's questions, with your last answers (M18)
export const changesKey = ["changes"] as const; // the last 10 files changed outside the page (M26)
export const notesKey = ["notes"] as const; // the agent writing notes on demand (M29)
export const picksKey = ["picks"] as const; // the change picker's choices and the one in use (M28)
export const runLiveKey = ["run-live"] as const; // the test run going on, line by line (M37)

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

// Run the project's tests. The result comes back in the view (`last_run`), so refetch it when the run ends.
// `folder`: a test setup picked in the run panel (M33).
export async function runTests(
  queryClient: QueryClient,
  folder?: string,
): Promise<void> {
  try {
    await postRun(folder);
  } finally {
    await queryClient.invalidateQueries({ queryKey: reviewKey });
  }
}

// GET /api/run/live: the run going on, as far as it got (M37). Asked only while a run goes on; "run-output" asks again.
export function useRunLive(enabled: boolean) {
  return useQuery({ queryKey: runLiveKey, queryFn: fetchRunLive, enabled });
}

async function fetchRunLive(): Promise<RunLive> {
  const { data, error, response } = await api.GET("/api/run/live");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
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
// (the agent may have edited a file: its card's "+3 −1" moves).
export async function askChat(
  queryClient: QueryClient,
  message: string,
  attachments: string[],
  onText: (text: string) => void,
): Promise<void> {
  try {
    await postChat(message, attachments, onText);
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
  body: ChatSettingsBody,
): Promise<void> {
  queryClient.setQueryData(chatSettingsKey, await putChatSettings(body));
}

// GET /api/changes: the last 10 outside changes, newest first (M26). useEvents adds each new burst to the cache.
export function useChanges() {
  return useQuery({ queryKey: changesKey, queryFn: fetchChanges });
}

async function fetchChanges(): Promise<ChangesView> {
  const { data, error, response } = await api.GET("/api/changes");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// GET /api/picks: the choices of the change picker (M28). useEvents refetches it: a photo may come or go.
export function usePicks() {
  return useQuery({ queryKey: picksKey, queryFn: fetchPicks });
}

async function fetchPicks(): Promise<PicksView> {
  const { data, error, response } = await api.GET("/api/picks");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// Show another choice: the server switches, then everything the page shows is fetched again (the chat too: a photo's
// chat is read-only).
export async function pickChange(
  queryClient: QueryClient,
  id: string,
): Promise<void> {
  queryClient.setQueryData(picksKey, await putPick(id));
  await queryClient.invalidateQueries({
    predicate: (query) => query.queryKey[0] !== picksKey[0],
  });
}

// GET /api/notes: the notes job (M29). useEvents refetches it on "notes-changed" (each output line, and the end).
export function useNotes() {
  return useQuery({ queryKey: notesKey, queryFn: fetchNotes });
}

async function fetchNotes(): Promise<NotesJob> {
  const { data, error, response } = await api.GET("/api/notes");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

export async function startNotes(queryClient: QueryClient): Promise<void> {
  queryClient.setQueryData(notesKey, await postNotes());
}

export async function stopNotes(queryClient: QueryClient): Promise<void> {
  queryClient.setQueryData(notesKey, await deleteNotes());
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

// GET /api/files/content: one file as rows (a diff for a changed file). Under filesKey, so one invalidate refetches both.
// The file view and a file card's code (M25) use the same key: one answer in the cache for both.
// `enabled` false: nothing is fetched yet (a file card with its code folded).
export function useFile(path: string, enabled = true) {
  return useQuery({
    queryKey: [...filesKey, path],
    queryFn: () => fetchFile(path),
    enabled,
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

// GET /api/flows: how the change runs, one flow per feature, as the agent drew it (M38).
export function useFlows() {
  return useQuery({ queryKey: flowsKey, queryFn: fetchFlows });
}

async function fetchFlows(): Promise<Flow[]> {
  const { data, error, response } = await api.GET("/api/flows");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// GET /api/questions: the questions, without their answers, each with your last answer (M18).
export function useQuestions() {
  return useQuery({ queryKey: questionsKey, queryFn: fetchQuestions });
}

async function fetchQuestions(): Promise<QuestionView[]> {
  const { data, error, response } = await api.GET("/api/questions");
  if (data === undefined) {
    throw toApiError(error, response);
  }
  return data;
}

// Check an answer, typed or picked. The answer goes into the question's `last` in the cache, so the box's count moves at once.
export function useCheckAnswer(n: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: AnswerBody) => postAnswer(n, body),
    onSuccess: (answer) => {
      queryClient.setQueryData<QuestionView[]>(questionsKey, (questions) =>
        questions?.map((question) =>
          question.n === n ? { ...question, last: answer } : question,
        ),
      );
    },
  });
}
