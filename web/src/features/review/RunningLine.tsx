// The run panel's top line while tests run (M37): "Running cargo test in src-tauri · 0:12". The page draws the timer
// from the run's start, one tick a second; no event for it. Before the command is known: "Running…".
import { useEffect, useState } from "react";
import type { RunLive } from "../../api/client";
import { elapsed, secondsSince } from "./elapsed";
import styles from "./RunningLine.module.css";

type Props = {
  live: RunLive | undefined; // GET /api/run/live; undefined until it answers
};

export function RunningLine({ live }: Props) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  if (live === undefined || live.started_at == null || live.command.length === 0) {
    return <span className={styles.running}>Running…</span>;
  }
  const where = live.folder === "." ? "" : ` in ${live.folder}`; // "" when it runs at the top
  const clock = elapsed(secondsSince(live.started_at, now)); // "0:12"
  return (
    <span className={styles.running}>
      {`Running ${live.command.join(" ")}${where} · `}
      <span className={styles.clock}>{clock}</span>
    </span>
  );
}
