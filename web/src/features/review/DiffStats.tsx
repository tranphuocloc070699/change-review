// "+3 −1": how many lines the change adds to a file and removes (file card, file view; M25 shares it).
// Takes a file card from GET /api/review or a file from GET /api/files/content: both carry the two counts.
import type { FileView } from "../../api/client";
import styles from "./DiffStats.module.css";

type Props = { file: Pick<FileView, "added" | "removed"> }; // {added: 3, removed: 1}

export function DiffStats({ file }: Props) {
  return (
    <span className={styles.stats}>
      <span className={styles.added}>+{file.added}</span>{" "}
      <span className={styles.removed}>−{file.removed}</span>
    </span>
  );
}
