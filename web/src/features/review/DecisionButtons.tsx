// The buttons of a card, from the `actions` the server sent (one source: core/status.py). Open: Reject, I typed it
// (steps only), Accept. Decided: Undo. An old change gets no actions, so no buttons. Each set pops in when it swaps.
import { Check, Keyboard, Undo2, X } from "lucide-react";
import type { Move } from "../../api/client";
import { Button } from "../../ui/Button";
import styles from "./DecisionButtons.module.css";

type Props = {
  actions: Move[]; // ["accept", "typed", "reject"] or ["reopen"] or []
  acceptLabel: string; // "Accept: copy into the project" (PLAN 6.5)
  rejectLabel: string; // "Reject this change"
  pending: boolean;
  onMove: (move: Move) => void;
  onReject: () => void; // opens the reason box; the reason box sends the reject
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

export function DecisionButtons({
  actions,
  acceptLabel,
  rejectLabel,
  pending,
  onMove,
  onReject,
}: Props) {
  if (actions.includes("reopen")) {
    return (
      <Button
        look="ghost"
        className={styles.enter}
        icon={<Undo2 {...ICON} />}
        disabled={pending}
        onClick={() => onMove("reopen")}
      >
        Undo
      </Button>
    );
  }
  if (actions.length === 0) {
    return null;
  }
  return (
    <div className={`${styles.row} ${styles.enter}`}>
      {actions.includes("reject") && (
        <Button
          look="soft"
          icon={<X {...ICON} />}
          aria-label={rejectLabel}
          disabled={pending}
          onClick={onReject}
        >
          Reject
        </Button>
      )}
      {actions.includes("typed") && (
        <Button
          look="soft"
          icon={<Keyboard {...ICON} />}
          disabled={pending}
          onClick={() => onMove("typed")}
        >
          I typed it
        </Button>
      )}
      {actions.includes("accept") && (
        <Button
          look="ink"
          icon={<Check {...ICON} />}
          aria-label={acceptLabel}
          disabled={pending}
          onClick={() => onMove("accept")}
        >
          Accept
        </Button>
      )}
    </div>
  );
}
