// The last test run, under the header: "Running…", or the summary in the pass / fail color, and the output (folded).
import { useState } from "react";
import type { RunResult } from "../../api/client";
import { FoldButton } from "../../ui/FoldButton";
import styles from "./RunPanel.module.css";

type Props = {
  running: boolean;
  lastRun: RunResult | null;
};

export function RunPanel({ running, lastRun }: Props) {
  const [open, setOpen] = useState(false);
  if (!running && lastRun === null) {
    return null;
  }
  return (
    <section role="status" aria-label="Test run" className={styles.panel}>
      <div className={styles.top}>
        {running ? (
          <span className={styles.running}>Running…</span>
        ) : (
          lastRun !== null && (
            <>
              <span
                className={styles.summary}
                data-tone={lastRun.exit_code === 0 ? "pass" : "fail"}
              >
                {lastRun.summary}
              </span>
              <span className={styles.time}>
                ran at {lastRun.finished_at.slice(11, 16)} · {lastRun.seconds}s
              </span>
            </>
          )
        )}
        <span className={styles.spacer} />
        {lastRun !== null && (
          <FoldButton
            open={open}
            showLabel="Show output"
            hideLabel="Hide output"
            onToggle={() => setOpen(!open)}
          />
        )}
      </div>
      {open && lastRun !== null && (
        <section role="region" aria-label="Test output">
          <pre className={styles.output}>{lastRun.output}</pre>
        </section>
      )}
    </section>
  );
}
