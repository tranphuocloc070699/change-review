// One changed file of the change (M27): its path, what the change does to it (new / changed / deleted), "+3 −1", and
// the "Show code" fold with its diff and line-note dots (M25: the file view's answer, same cache, same rows).
import { useState } from "react";
import type { FileCard as FileCardView } from "../../api/client";
import { useFile } from "../../api/queries";
import { Card } from "../../ui/Card";
import { FoldButton } from "../../ui/FoldButton";
import { DiffStats } from "./DiffStats";
import { FileLines } from "./FileLines";
import styles from "./FileCard.module.css";
import { KindBadge } from "./KindBadge";

type Props = {
  file: FileCardView; // {path: "src/app/maven.py", kind: "changed", added: 3, removed: 1}
  index: number; // 0 for the first card: staggers its rise
};

export function FileCard({ file, index }: Props) {
  // Cards open with their code shown: reading the code is the point of the page.
  const [open, setOpen] = useState(true);
  // Fetched only while the code shows; the file view of the same path reads the same cache entry.
  const lines = useFile(file.path, open);

  return (
    <Card label={file.path} index={index}>
      <div className={styles.top}>
        <span className={styles.path}>{file.path}</span>
        <KindBadge kind={file.kind} path={file.path} />
        <span className={styles.spacer} />
        <DiffStats file={file} />
      </div>
      <FoldButton
        open={open}
        showLabel="Show code"
        hideLabel="Hide code"
        onToggle={() => setOpen(!open)}
      />
      {open && (
        // data-reveal: the code rises in each time the fold opens (motion.css --reveal); tests find it by this.
        <div className={styles.code} data-reveal>
          {lines.isError && (
            <div role="alert" className={styles.error}>
              {lines.error.message}
            </div>
          )}
          {lines.data && <FileLines file={lines.data} marked={null} />}
        </div>
      )}
    </Card>
  );
}
