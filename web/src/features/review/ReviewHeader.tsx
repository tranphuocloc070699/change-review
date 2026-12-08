// The header: change number, title, how much is decided ("0/3 changes · 0/3 tests"), the ⋮ menu and Done.
import type { ReviewView } from "../../api/client";
import { DoneButton } from "./DoneButton";
import { MoreMenu, type Notice } from "./MoreMenu";
import styles from "./ReviewHeader.module.css";

type Props = {
  view: ReviewView;
  onNotice: (notice: Notice | null) => void;
};

export function ReviewHeader({ view, onNotice }: Props) {
  const changesDone = countDecided(view.steps);
  const testsDone = countDecided(view.tests);

  return (
    <header className={styles.header}>
      <span className={styles.number}>{view.change}</span>
      <h1 className={styles.title}>{view.title}</h1>
      <span className={styles.progress}>
        {changesDone}/{view.steps.length} changes · {testsDone}/
        {view.tests.length} tests
      </span>
      <span className={styles.spacer} />
      <MoreMenu view={view} onNotice={onNotice} />
      <DoneButton view={view} onNotice={onNotice} />
    </header>
  );
}

// Decided = anything but "open".
function countDecided(items: { status: string }[]): number {
  let count = 0;
  for (const item of items) {
    if (item.status !== "open") {
      count += 1;
    }
  }
  return count;
}
