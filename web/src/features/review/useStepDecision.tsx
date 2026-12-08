// A step's decision controls: the buttons (Reject, I typed it, Accept / Undo) and the notes under them (the reason
// box, a refusal). One source for the step card and the file view (M12), which show them in different places.
import type { ReactNode } from "react";
import type { Move, StepView } from "../../api/client";
import { useMoveStep } from "../../api/queries";
import { DecisionButtons } from "./DecisionButtons";
import { DecisionNotes } from "./DecisionNotes";
import { useDecision } from "./useDecision";

export function useStepDecision(step: StepView): {
  buttons: ReactNode;
  notes: ReactNode;
} {
  const moveStep = useMoveStep();
  const decision = useDecision((move: Move, reason?: string) =>
    moveStep.mutateAsync({ id: step.id, move, reason }),
  );
  return {
    buttons: (
      <DecisionButtons
        actions={step.actions}
        acceptLabel="Accept: copy into the project"
        rejectLabel="Reject this change"
        pending={decision.pending}
        onMove={(move) => void decision.decide(move)}
        onReject={decision.startReject}
      />
    ),
    notes: (
      <DecisionNotes
        status={step.status}
        reason={step.reason}
        rejecting={decision.rejecting}
        error={decision.error}
        onMove={(move, reason) => void decision.decide(move, reason)}
        onCancelReject={decision.cancelReject}
      />
    ),
  };
}
