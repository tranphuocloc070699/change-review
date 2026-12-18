// The last test run, under the header: "Running…", or the summary in the pass / fail color, and the output (folded).
// The output stays in the page while shut, so it can slide open and shut (M17); `inert` keeps it out of reach then.
// The whole box does the same before the first run (round 7): it grows open, so the page under it slides down instead
// of jumping, and each swap of the top line ("Running…" -> the summary) fades in.
// A run that couldn't start (M33: no setup, two setups, a missing tool) shows its hint instead, with Retry.
// M37: while it runs, the top line names the command and a timer, the last 8 lines show under it, and `Show output`
// opens all of it so far. A run that tested nothing ("0 passed; 0 failed") is in the warning color, not green.
import { useState } from "react";
import type { RunResult } from "../../api/client";
import { useRunLive } from "../../api/queries";
import { FoldButton } from "../../ui/FoldButton";
import { Grow } from "../../ui/Grow";
import { RunHint } from "./RunHint";
import { RunningLine } from "./RunningLine";
import styles from "./RunPanel.module.css";

const TAIL_LINES = 8; // how many of the newest lines show under "Running …" (M37)

type Props = {
  running: boolean;
  lastRun: RunResult | null;
  onInstall: (command: string) => void; // M36: an install command for the page's terminal (App.tsx)
};

export function RunPanel({ running, lastRun, onInstall }: Props) {
  const [open, setOpen] = useState(false);
  const live = useRunLive(running).data;
  const shown = running || lastRun !== null;
  const ran = lastRun !== null && lastRun.hint === null; // finished, and something ran
  const liveLines = running && live !== undefined ? live.lines : [];
  const tail = liveLines.slice(-TAIL_LINES);
  // while it runs: the lines so far; after: the last 300 lines of the run
  const output = running ? liveLines.join("\n") : (lastRun?.output ?? "");
  return (
    // the status is the part that grows: 0 px tall (hidden) while shut
    <Grow
      open={shown}
      outerClassName={styles.box}
      role="status"
      aria-label="Test run"
    >
      <div className={styles.panel}>
        <div className={styles.top}>
          {running ? (
            <RunningLine live={live} />
          ) : (
            ran && (
              <>
                <span
                  key={`summary-${lastRun.finished_at}`}
                  className={styles.summary}
                  data-tone={tone(lastRun)}
                >
                  {lastRun.summary}
                </span>
                <span
                  key={`time-${lastRun.finished_at}`}
                  className={styles.time}
                >
                  {`ran at ${lastRun.finished_at.slice(11, 16)} · ${lastRun.seconds}s`}
                </span>
              </>
            )
          )}
          <span className={styles.spacer} />
          {(running || ran) && (
            <FoldButton
              open={open}
              showLabel="Show output"
              hideLabel="Hide output"
              onToggle={() => setOpen(!open)}
            />
          )}
        </div>
        {running && !open && tail.length > 0 && (
          <pre className={styles.tail} aria-label="Latest output">
            {tail.join("\n")}
          </pre>
        )}
        {!running && lastRun?.hint && (
          <RunHint
            key={lastRun.finished_at}
            result={lastRun}
            running={running}
            onInstall={onInstall}
          />
        )}
        {(running || ran) && (
          <Grow open={open} role="region" aria-label="Test output">
            <pre className={styles.output}>{output}</pre>
          </Grow>
        )}
      </div>
    </Grow>
  );
}

// The summary's color: green when all passed, the warning color when nothing was tested (M37), red otherwise.
function tone(run: RunResult): "pass" | "warn" | "fail" {
  if (run.no_tests) {
    return "warn";
  }
  return run.exit_code === 0 ? "pass" : "fail";
}
