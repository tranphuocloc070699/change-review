// The "What changed" button in the header (M26): a click opens the last 10 files changed outside the page, newest
// first, with the time and whose copy it was. The box is the app's Popover (opens on hover too, Escape closes it).
import { History } from "lucide-react";
import { HOVER_MS, Popover } from "../../ui/Popover";
import { clockTime, KIND_LABEL } from "./changeText";
import styles from "./WhatChanged.module.css";
import type { FreshChanges } from "./useFreshChanges";

type Props = { fresh: FreshChanges };

export function WhatChanged({ fresh }: Props) {
  return (
    <Popover
      delay={HOVER_MS}
      openOnClick
      className={styles.box}
      trigger={(tipId) => (
        <button
          type="button"
          className={styles.button}
          aria-describedby={tipId}
        >
          <History size={16} strokeWidth={1.75} aria-hidden="true" />
          What changed
        </button>
      )}
    >
      <span className={styles.title}>Changed on disk, newest first</span>
      {/* role="list": a list with its bullets taken off loses the role in Safari */}
      <ul role="list" aria-label="Recent changes" className={styles.list}>
        {fresh.all.map((change, index) => (
          <li
            key={`${change.id}-${change.path}-${change.kind}`}
            className={styles.item}
            style={{ animationDelay: `calc(${index} * var(--stagger-row))` }}
          >
            <span className={styles.time}>{clockTime(change.time)}</span>
            <span className={styles.path}>{change.path}</span>
            <span className={styles.kind}>{KIND_LABEL[change.kind]}</span>
          </li>
        ))}
      </ul>
      {fresh.all.length === 0 && (
        <span className={styles.empty}>
          Nothing changed outside the page since the server started.
        </span>
      )}
    </Popover>
  );
}
