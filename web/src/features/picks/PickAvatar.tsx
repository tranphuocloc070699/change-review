// The avatar of a choice (M32): a box always 44 × 24 px, so the title next to it never moves when the choice
// changes. A photo shows its number ("005"), Unchecked a pulsing green dot, All my changes the commit icon.
// In the header it is an image named "Showing 005"; in the picker's rows it is decoration (the row has the name).
import { GitCommitHorizontal } from "lucide-react";
import styles from "./PickAvatar.module.css";

type Props = {
  id: string; // "005", "new", "all"; "005-later" when a branch has two 005s (M40): the box shows "005"
  decorative?: boolean;
};

export function PickAvatar({ id, decorative = false }: Props) {
  const name =
    id === "new" ? "Unchecked" : id === "all" ? "All my changes" : id;
  const kind = id === "new" ? "live" : id === "all" ? "all" : "photo";
  return (
    <span
      className={styles.avatar}
      data-kind={kind}
      role={decorative ? undefined : "img"}
      aria-label={decorative ? undefined : `Showing ${name}`}
      aria-hidden={decorative ? true : undefined}
    >
      {kind === "live" && <span className={styles.dot} />}
      {kind === "all" && (
        <GitCommitHorizontal size={16} strokeWidth={1.75} aria-hidden="true" />
      )}
      {kind === "photo" && id.split("-")[0]}
    </span>
  );
}
