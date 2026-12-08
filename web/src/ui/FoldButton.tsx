// The "Show code" / "Hide code" button under a card. The card owns the open state; this only draws the button.
import { ChevronDown, ChevronUp } from "lucide-react";
import styles from "./FoldButton.module.css";

type Props = {
  open: boolean;
  showLabel: string; // "Show code"
  hideLabel: string; // "Hide code"
  onToggle: () => void;
};

export function FoldButton({ open, showLabel, hideLabel, onToggle }: Props) {
  const Icon = open ? ChevronUp : ChevronDown;
  return (
    <button
      type="button"
      className={styles.fold}
      aria-expanded={open}
      onClick={onToggle}
    >
      <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
      {open ? hideLabel : showLabel}
    </button>
  );
}
