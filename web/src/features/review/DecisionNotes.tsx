// What shows under a card's top row about its decision: the reason box while rejecting, the server's refusal,
// and the reason of a rejected card.
import type { Move } from "../../api/client";
import { RejectInput } from "./RejectInput";
import styles from "./DecisionNotes.module.css";

type Props = {
  status: string;
  reason: string | null | undefined;
  rejecting: boolean;
  error: string | null;
  onMove: (move: Move, reason?: string) => void;
  onCancelReject: () => void;
};

export function DecisionNotes({
  status,
  reason,
  rejecting,
  error,
  onMove,
  onCancelReject,
}: Props) {
  return (
    <>
      {rejecting && (
        <RejectInput
          onSubmit={(text) => onMove("reject", text)}
          onCancel={onCancelReject}
        />
      )}
      {error !== null && (
        <div role="alert" className={styles.error}>
          {error}
        </div>
      )}
      {status === "rejected" && reason && (
        <div className={styles.reason}>Why: {reason}</div>
      )}
    </>
  );
}
