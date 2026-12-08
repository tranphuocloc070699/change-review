// One step of the change: its title, decision, buttons, path, state badge, chat edits, purpose, how it works, code.
import { MessageSquare } from "lucide-react";
import { useState } from "react";
import type { StepView } from "../../api/client";
import { useChatTarget } from "../../state/chatTarget";
import { Button } from "../../ui/Button";
import { Badge, type BadgeTone } from "../../ui/Badge";
import { Card } from "../../ui/Card";
import { FoldButton } from "../../ui/FoldButton";
import { stepDecisionHelp, stepStateHelp } from "./badgeHelp";
import { CodeBlock } from "./CodeBlock";
import { StatusPill, TONE } from "./StatusPill";
import styles from "./StepCard.module.css";
import { useStepDecision } from "./useStepDecision";

type Props = {
  step: StepView;
  number: number; // 1 for the first step: "Step 1 · TestCase and Adapter"; also staggers its rise
};

// The state compares the project's file with the one in project-files (adapters/workspace.py: step_state).
const STATE_BADGE: Record<
  StepView["state"],
  { label: string; tone: BadgeTone }
> = {
  missing: { label: "Not in the project", tone: "gray" },
  same: { label: "Same as project-files", tone: "pass" },
  different: { label: "Different", tone: "warn" },
};

export function StepCard({ step, number }: Props) {
  // Steps open with their code shown: reading the code is the point of the page.
  const [open, setOpen] = useState(true);
  const decision = useStepDecision(step);
  const chat = useChatTarget();
  const badge = STATE_BADGE[step.state];
  const kindLabel = step.kind === "new" ? "new file" : "changed";

  return (
    <Card label={step.title} tone={TONE[step.status]} index={number - 1}>
      <div className={styles.top}>
        <span className={styles.title}>
          Step {number} · {step.title}
        </span>
        <StatusPill status={step.status} help={stepDecisionHelp(step)} />
        {/* keyed by its text: a new state pops in */}
        <Badge key={badge.label} tone={badge.tone} help={stepStateHelp(step)}>
          {badge.label}
        </Badge>
        <span className={styles.spacer} />
        <Button
          look="ghost"
          icon={
            <MessageSquare size={16} strokeWidth={1.75} aria-hidden="true" />
          }
          aria-label="Ask about this step"
          title="Ask about this step"
          onClick={() => chat.setStepId(step.id)}
        />
        {decision.buttons}
      </div>
      {decision.notes}
      <div className={styles.path}>
        {step.file} · {kindLabel}
      </div>
      {step.edits.length > 0 && (
        <div className={styles.edited}>
          <b>Edited in chat:</b> {editsText(step.edits)}
        </div>
      )}
      <div className={styles.purpose}>{step.purpose}</div>
      <FoldButton
        open={open}
        showLabel="Show code and how it works"
        hideLabel="Hide code"
        onToggle={() => setOpen(!open)}
      />
      {open && (
        <div className={styles.body}>
          <div className={styles.how}>
            <b>How it works:</b> {step.how}
          </div>
          {step.code === null ? (
            <div role="note" className={styles.warning}>
              {step.warning}
            </div>
          ) : (
            <CodeBlock code={step.code} path={step.file} />
          )}
        </div>
      )}
    </Card>
  );
}

// [{what: "use a parser"}, {what: "rename it"}] -> "use a parser, then rename it"
function editsText(edits: StepView["edits"]): string {
  return edits.map((edit) => edit.what).join(", then ");
}
