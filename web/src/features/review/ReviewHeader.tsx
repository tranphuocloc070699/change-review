// The header: the change number when a review file names one ("005"), the title, the source's label under it when the
// title is not already the label ("Uncommitted changes since HEAD"), then `extra` and the ⋮ menu.
// `extra` is the "What changed" button (M26) and `picker` the change picker (M28), made in App.tsx (features meet only
// there). With a picker (M32, option A), the avatar and the title are its button: `picker` gets that face and draws
// the range under it; the label line goes ("Change 005" would say the number twice).
import type { ReactNode } from "react";
import type { ReviewView } from "../../api/client";
import { MoreMenu, type Notice } from "./MoreMenu";
import styles from "./ReviewHeader.module.css";

type Props = {
  view: ReviewView;
  onNotice: (notice: Notice | null) => void;
  extra?: ReactNode;
  picker?: (face: ReactNode) => ReactNode;
  avatar?: ReactNode;
};

export function ReviewHeader({ view, onNotice, extra, picker, avatar }: Props) {
  // keyed: another choice's title fades in (--fade-in)
  const title = (
    <h1 key={view.title} className={styles.title}>
      {view.title}
    </h1>
  );
  return (
    <header className={styles.header} data-picking={picker !== undefined}>
      {picker !== undefined ? (
        picker(
          <>
            {avatar}
            {title}
          </>,
        )
      ) : (
        <>
          {view.change !== null && (
            <span className={styles.number}>{view.change}</span>
          )}
          <div className={styles.titles}>
            {title}
            {view.label !== view.title && (
              <p className={styles.label}>{view.label}</p>
            )}
          </div>
        </>
      )}
      <span className={styles.spacer} />
      {extra}
      <MoreMenu running={view.running} onNotice={onNotice} />
    </header>
  );
}
