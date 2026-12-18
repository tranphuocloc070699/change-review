// The header's "Hide side panels" button (M30): does what `\` does. It hides both side panels, or shows both when both
// are hidden; its tooltip names the keys, so the button also teaches them.
import { Columns3 } from "lucide-react";
import { HOVER_MS, Popover } from "./Popover";
import styles from "./PanelsButton.module.css";

type Props = {
  bothHidden: boolean;
  onClick: () => void;
};

export function PanelsButton({ bothHidden, onClick }: Props) {
  const label = bothHidden ? "Show side panels" : "Hide side panels";
  return (
    <Popover
      delay={HOVER_MS}
      trigger={(tipId) => (
        <button
          type="button"
          className={styles.button}
          aria-label={label}
          aria-describedby={tipId}
          aria-pressed={bothHidden}
          onClick={onClick}
        >
          <Columns3 size={16} strokeWidth={1.75} aria-hidden="true" />
        </button>
      )}
    >
      {label} <kbd className={styles.key}>\</kbd> · files <kbd className={styles.key}>[</kbd> · chat{" "}
      <kbd className={styles.key}>]</kbd>
    </Popover>
  );
}
