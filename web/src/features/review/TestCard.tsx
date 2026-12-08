// One test the AI wrote: its name, decision, buttons, file, what it checks, notes, and its code (folded).
import { useState } from "react";
import type { Move, TestView } from "../../api/client";
import { useMoveTest } from "../../api/queries";
import { Card } from "../../ui/Card";
import { FoldButton } from "../../ui/FoldButton";
import { testDecisionHelp } from "./badgeHelp";
import { CodeBlock } from "./CodeBlock";
import { DecisionButtons } from "./DecisionButtons";
import { DecisionNotes } from "./DecisionNotes";
import { StatusPill, TONE } from "./StatusPill";
import styles from "./TestCard.module.css";
import { useDecision } from "./useDecision";

type Props = {
  test: TestView;
  index: number; // 0 for the first test card: staggers its rise
};

export function TestCard({ test, index }: Props) {
  // Tests start folded: there are often many, and the name says most of it.
  const [open, setOpen] = useState(false);
  // The notes of the last Accept: things to do by hand ("make_pom is not in tests/test_maven.py: ...").
  const [notes, setNotes] = useState<string[]>([]);
  const moveTest = useMoveTest();
  const decision = useDecision(async (move: Move, reason?: string) => {
    const answer = await moveTest.mutateAsync({
      name: test.name,
      move,
      reason,
    });
    setNotes(answer.notes ?? []);
  });

  return (
    <Card label={test.name} tone={TONE[test.status]} index={index}>
      <div className={styles.top}>
        <span className={styles.name}>{test.name}</span>
        <StatusPill status={test.status} help={testDecisionHelp(test)} />
        <span className={styles.spacer} />
        <DecisionButtons
          actions={test.actions}
          acceptLabel="Accept: write this test with the ai_generated mark"
          rejectLabel="Reject: don't write this test"
          pending={decision.pending}
          onMove={(move) => void decision.decide(move)}
          onReject={decision.startReject}
        />
      </div>
      <DecisionNotes
        status={test.status}
        reason={test.reason}
        rejecting={decision.rejecting}
        error={decision.error}
        onMove={(move, reason) => void decision.decide(move, reason)}
        onCancelReject={decision.cancelReject}
      />
      {notes.length > 0 && (
        <div role="note" className={styles.notes}>
          {notes.join(" ")}
        </div>
      )}
      <div className={styles.file}>{test.file}</div>
      <div className={styles.checks}>Checks that {test.checks}.</div>
      <FoldButton
        open={open}
        showLabel="Show code"
        hideLabel="Hide code"
        onToggle={() => setOpen(!open)}
      />
      {open &&
        (test.code === null ? (
          <div role="note" className={styles.missing}>
            No function {test.name} in the test file in project-files.
          </div>
        ) : (
          <CodeBlock code={test.code} path={test.file} />
        ))}
    </Card>
  );
}
