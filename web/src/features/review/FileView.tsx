// One file in the middle (M12), opened from the files panel or a question: its path, what the change does to it, and
// its lines (a diff for a file this change touches, the whole file for another; a deleted file shows what it had).
import { useFile } from "../../api/queries";
import { DiffStats } from "./DiffStats";
import { FileLines } from "./FileLines";
import styles from "./FileView.module.css";
import { KindBadge } from "./KindBadge";

type Props = {
  path: string; // "src/app/__init__.py"
  marked: [number, number] | null; // lines a question points at (M18)
};

export function FileView({ path, marked }: Props) {
  const file = useFile(path);

  return (
    <section aria-label="File" className={styles.view}>
      <div className={styles.top}>
        <h2 className={styles.path}>{path}</h2>
        {file.data && (
          <>
            <KindBadge kind={file.data.kind ?? "none"} path={path} long />
            {file.data.kind !== null && <DiffStats file={file.data} />}
          </>
        )}
      </div>
      {file.isError && (
        <div role="alert" className={styles.empty}>
          {file.error.message}
        </div>
      )}
      {file.data && <FileLines file={file.data} marked={marked} />}
    </section>
  );
}
