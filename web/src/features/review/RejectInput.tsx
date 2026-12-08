// The one-line "Why? (optional)" box Reject opens. Enter rejects with the text (empty = no reason), Escape cancels.
import { useState, type KeyboardEvent } from "react";
import styles from "./RejectInput.module.css";

type Props = {
  onSubmit: (reason: string) => void;
  onCancel: () => void;
};

export function RejectInput({ onSubmit, onCancel }: Props) {
  const [reason, setReason] = useState("");

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>): void {
    if (event.key === "Enter") {
      event.preventDefault();
      onSubmit(reason);
    }
    if (event.key === "Escape") {
      onCancel();
    }
  }

  return (
    <label className={styles.box}>
      <span className={styles.label}>Why? (optional)</span>
      <input
        className={styles.input}
        aria-label="Why? (optional)"
        placeholder="Enter to reject, Escape to cancel"
        autoFocus
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        onKeyDown={onKeyDown}
      />
    </label>
  );
}
