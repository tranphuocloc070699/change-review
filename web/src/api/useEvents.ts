// The live channel (PLAN 2.4): the server sends "review-changed" when an agent writes a file, and "run-started" /
// "run-finished" around a test run (M6); the page refetches, so every open page shows "Running…" and the result.
// Events carry no data, so there is one way to get state: GET /api/review.
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { filesKey, reviewKey } from "./queries";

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
    }

    for (const name of EVENTS) {
      source.addEventListener(name, onReviewChanged);
    }
    // Cleanup undoes everything setup did, so StrictMode's second setup leaves exactly one stream (practices/react.md).
    return () => {
      for (const name of EVENTS) {
        source.removeEventListener(name, onReviewChanged);
      }
      source.close();
    };
  }, [queryClient]);
}
