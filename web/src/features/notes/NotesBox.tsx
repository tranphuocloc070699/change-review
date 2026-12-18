// Notes on demand (M29): at the top of the Changes tab when the change has no notes, or old ones. The button asks the
// chat agent; the server checks its JSON and saves it, and the page shows the notes like a review file's. While it
// runs: "Writing notes…", the agent's output as it comes, and Stop. Leaving the page doesn't stop it (the server keeps
// the job; GET /api/notes picks it up again).
import { useQueryClient } from "@tanstack/react-query";
import { Sparkles, Square } from "lucide-react";
import { useState } from "react";
import { startNotes, stopNotes, useNotes } from "../../api/queries";
import { Button } from "../../ui/Button";
import styles from "./NotesBox.module.css";

type Props = {
  missing: boolean; // the change has no notes at all
  stale: boolean; // the agent's notes explain an older diff
};

export function NotesBox({ missing, stale }: Props) {
  const queryClient = useQueryClient();
  const job = useNotes();
  // A refusal of the click itself (409: another page started a job first).
  const [refused, setRefused] = useState<string | null>(null);
  const running = job.data?.running ?? false;
  const lines = job.data?.lines ?? [];
  const error = refused ?? job.data?.error ?? null;

  if (!missing && !stale && !running) {
    return null;
  }

  function start(): void {
    setRefused(null);
    startNotes(queryClient).catch((reason: unknown) => {
      setRefused(reason instanceof Error ? reason.message : String(reason));
    });
  }

  return (
    <section aria-label="Notes" className={styles.box}>
      <div className={styles.top}>
        <span className={styles.text}>
          {running
            ? "Writing notes…"
            : stale
              ? "Notes are older than the diff: write again."
              : "This change has no notes."}
        </span>
        <span className={styles.spacer} />
        {running ? (
          <Button
            look="soft"
            icon={<Square size={16} strokeWidth={1.75} />}
            onClick={() => void stopNotes(queryClient)}
          >
            Stop
          </Button>
        ) : (
          <Button
            look="ink"
            icon={<Sparkles size={16} strokeWidth={1.75} />}
            onClick={start}
          >
            Write notes with the agent
          </Button>
        )}
      </div>
      {lines.length > 0 && (
        <pre role="log" aria-label="Agent output" className={styles.output}>
          {lines.join("\n")}
        </pre>
      )}
      {error !== null && !running && (
        <p role="alert" className={styles.error}>
          {error}
        </p>
      )}
    </section>
  );
}
