// Which outside change is news right now (M26): the newest burst, for ~6 s after it came, and only when it came after
// the page loaded (a reload shows old changes in the list, not as a notice). App gives it to the notice and to the
// files panel, so both light up and go out together.
import { useEffect, useState } from "react";
import type { FileChange } from "../../api/client";
import { useChanges } from "../../api/queries";
import { newestBurst } from "./changeText";

export const NOTICE_MS = 6000;

export type FreshChanges = {
  latest: FileChange[]; // the newest burst; kept while the notice slides shut, so its text doesn't vanish first
  showing: boolean; // true for ~6 s after a new burst
  all: FileChange[]; // the last 10, newest first
};

export function useFreshChanges(): FreshChanges {
  const changes = useChanges();
  const all = changes.data?.changes ?? [];
  const newestId = all[0]?.id ?? 0;
  // The newest id when the page first got the list: anything at or under it is old news.
  const [seenAtLoad, setSeenAtLoad] = useState<number | null>(null);
  if (changes.data !== undefined && seenAtLoad === null) {
    // Set while rendering, once: React's way to keep something from an earlier render (react.dev, useState,
    // "Storing information from previous renders"), not an effect that copies state.
    setSeenAtLoad(newestId);
  }
  // The last burst whose ~6 s are over.
  const [doneId, setDoneId] = useState(0);
  const showing =
    seenAtLoad !== null && newestId > seenAtLoad && newestId > doneId;

  // A timer is outside React: start it for a new burst, and stop it in cleanup (a newer burst restarts the 6 s).
  useEffect(() => {
    if (!showing) {
      return;
    }
    const timer = setTimeout(() => setDoneId(newestId), NOTICE_MS);
    return () => clearTimeout(timer);
  }, [showing, newestId]);

  return { latest: newestBurst(all), showing, all };
}
