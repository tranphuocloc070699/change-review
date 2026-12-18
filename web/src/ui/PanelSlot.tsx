// A side panel that can slide shut (M30): Project files on the left, the chat on the right. Hidden, its width goes to 0
// over --slow (the code and questions take the space) and a thin strip stays on the page's edge; a click on the strip
// brings the panel back, so a person who doesn't know the keys still finds it. The panel stays mounted while hidden:
// the chat's terminal keeps running, and the files panel keeps its open folders.
import { PanelLeftOpen, PanelRightOpen } from "lucide-react";
import type { ReactNode } from "react";
import styles from "./PanelSlot.module.css";

type Props = {
  side: "left" | "right";
  hidden: boolean;
  showLabel: string; // "Show Project files": the strip's name
  keyHint: string; // "[": named in the strip's tooltip
  onShow: () => void;
  children: ReactNode;
};

export function PanelSlot({ side, hidden, showLabel, keyHint, onShow, children }: Props) {
  const Icon = side === "left" ? PanelLeftOpen : PanelRightOpen;
  const strip = hidden && (
    <button
      type="button"
      className={styles.strip}
      aria-label={showLabel}
      title={`${showLabel} (${keyHint})`}
      onClick={onShow}
    >
      <Icon size={12} strokeWidth={1.75} aria-hidden="true" />
    </button>
  );
  return (
    <div className={styles.slot}>
      {side === "left" && strip}
      {/* inert: nothing in a hidden panel takes the focus or a click while it slides shut */}
      <div className={styles.clip} data-hidden={hidden} inert={hidden}>
        {children}
      </div>
      {side === "right" && strip}
    </div>
  );
}
