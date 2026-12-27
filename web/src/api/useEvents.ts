// The live channel (PLAN 2.4): the server sends "review-changed" when an agent writes a file, and "run-started" /
// "run-finished" around a test run (M6); the page refetches, so every open page shows "Running…" and the result.
// Events carry no data the page reads, so there is one way to get state: GET /api/review. Since M26 "files-changed"
// says a file changed outside the page (its data has the burst); the page refetches GET /api/changes, which keeps
// the last 10, so the server alone decides what is kept. Since M37 "run-output" says a running test printed more lines:
// the page asks GET /api/run/live again.
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import {
  changesKey,
  filesKey,
  flowsKey,
  notesKey,
  picksKey,
  questionsKey,
  reviewKey,
  runLiveKey,
} from "./queries";

const EVENTS = ["review-changed", "run-started", "run-finished"];

export function useEvents(): void {
  const queryClient = useQueryClient();

  useEffect(() => {
    // The browser sends the token cookie with it, and reconnects by itself after `retry` ms if the stream drops.
    const source = new EventSource("/api/events");

    function onReviewChanged(): void {
      void queryClient.invalidateQueries({ queryKey: reviewKey });
      // An agent wrote a file: the files panel and the open file may show it (M12).
      void queryClient.invalidateQueries({ queryKey: filesKey });
      // The agent may have rewritten the flows or the questions: the Diagram and Questions tabs follow (M18, M38).
      void queryClient.invalidateQueries({ queryKey: flowsKey });
      void queryClient.invalidateQueries({ queryKey: questionsKey });
      // `check` may have taken a photo, or the folder moved on since one: the picker's choices follow (M28).
      void queryClient.invalidateQueries({ queryKey: picksKey });
    }

    function onFilesChanged(): void {
      void queryClient.invalidateQueries({ queryKey: changesKey });
    }

    // A running test printed more lines (M37).
    function onRunOutput(): void {
      void queryClient.invalidateQueries({ queryKey: runLiveKey });
    }

    // A new run starts with no lines: drop the last run's, so they never show under "Running …" (M37).
    function onRunStarted(): void {
      void queryClient.resetQueries({ queryKey: runLiveKey });
    }

    // The agent printed a line of its notes, or the job ended (M29).
    function onNotesChanged(): void {
      void queryClient.invalidateQueries({ queryKey: notesKey });
    }

    for (const name of EVENTS) {
      source.addEventListener(name, onReviewChanged);
    }
    source.addEventListener("files-changed", onFilesChanged);
    source.addEventListener("notes-changed", onNotesChanged);
    source.addEventListener("run-started", onRunStarted);
    source.addEventListener("run-output", onRunOutput);
    // Cleanup undoes everything setup did, so StrictMode's second setup leaves exactly one stream (practices/react.md).
    return () => {
      for (const name of EVENTS) {
        source.removeEventListener(name, onReviewChanged);
      }
      source.removeEventListener("files-changed", onFilesChanged);
      source.removeEventListener("notes-changed", onNotesChanged);
      source.removeEventListener("run-started", onRunStarted);
      source.removeEventListener("run-output", onRunOutput);
      source.close();
    };
  }, [queryClient]);
}
