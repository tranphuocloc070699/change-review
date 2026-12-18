// Switching the change picker (M32, PLAN 1b): the server switches, the page fetches the new choice, and meanwhile the
// old diff stays. Only when the answer takes longer than 150 ms does it dim; a fast answer goes straight to the new
// diff, so nothing flickers. `switched` counts finished switches: the content is keyed on it, so the new cards rise in.
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { pickChange } from "../../api/queries";

export const DIM_AFTER_MS = 150; // a local server usually answers faster: then there is no dim at all

export type PickSwitch = {
  pick: (id: string) => void; // "005"
  shown: string | undefined; // the choice the diff shows now: the old one until the new one has loaded
  dimmed: boolean; // true from 150 ms after a pick until its diff has loaded
  switched: number; // 2 after two switches
  error: string | null; // "No choice '004': the photos may have changed, reload the page."
};

export function usePickSwitch(current: string | undefined): PickSwitch {
  const queryClient = useQueryClient();
  const [loadingFrom, setLoadingFrom] = useState<string | null>(null); // "005": what showed when the pick started
  const [dimmed, setDimmed] = useState(false);
  const [switched, setSwitched] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // A dim timer still running when the page goes away must not fire.
  useEffect(() => () => stopTimer(), []);

  function stopTimer(): void {
    if (timer.current !== null) {
      clearTimeout(timer.current);
      timer.current = null;
    }
  }

  function pick(id: string): void {
    setError(null);
    setLoadingFrom((from) => from ?? current ?? null); // a second pick while loading keeps the first "from"
    stopTimer();
    timer.current = setTimeout(() => setDimmed(true), DIM_AFTER_MS);
    pickChange(queryClient, id)
      .then(() => setSwitched((count) => count + 1))
      .catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : String(reason));
      })
      .finally(() => {
        stopTimer();
        setDimmed(false);
        setLoadingFrom(null);
      });
  }

  return { pick, shown: loadingFrom ?? current, dimmed, switched, error };
}
