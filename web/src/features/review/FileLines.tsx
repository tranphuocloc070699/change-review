// One file's answer from GET /api/files/content, drawn (M25): its rows (a diff for a touched file, with its line notes)
// or, when there are none, the note why ("Binary file: not shown.") or "This file is empty.". The file view and a
// file card's code both draw it here, so they show the same thing.
import type { FileView } from "../../api/client";
import { DiffLines } from "./DiffLines";
import styles from "./FileLines.module.css";

type Props = {
  file: FileView;
  marked: [number, number] | null; // lines a question points at (M18); null in a file card
};

export function FileLines({ file, marked }: Props) {
  if (file.lines.length === 0) {
    return <div className={styles.empty}>{file.note ?? "This file is empty."}</div>;
  }
  return (
    <DiffLines
      path={file.path}
      lines={file.lines}
      isDiff={file.kind === "changed" || file.kind === "deleted"} // a deleted file: all "-" rows, old numbers
      notes={file.line_notes}
      marked={marked}
    />
  );
}

