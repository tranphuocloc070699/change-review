// The line under the header for ~6 s after a file changed outside the page (M26): "Updated 10:42:15 · maven.py (your
// file)". It slides open and shut by height (Grow), so the tabs under it move instead of jumping.
import { RotateCw } from "lucide-react";
import { Grow } from "../../ui/Grow";
import { noticeText } from "./changeText";
import styles from "./ChangesNotice.module.css";
import type { FreshChanges } from "./useFreshChanges";

type Props = { fresh: FreshChanges };

export function ChangesNotice({ fresh }: Props) {
  const burstId = fresh.latest[0]?.id ?? 0;
  return (
    <Grow
      open={fresh.showing}
      outerClassName={styles.box}
      role="status"
      aria-label="Changed on disk"
    >
      <div className={styles.line}>
        <RotateCw size={14} strokeWidth={1.75} aria-hidden="true" />
        {/* key: a newer burst fades its text in, instead of swapping in one frame */}
        <span key={burstId} className={styles.text}>
          {noticeText(fresh.latest)}
        </span>
      </div>
    </Grow>
  );
}
