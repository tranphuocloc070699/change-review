// One file in the middle (M12), opened from the files panel: its path, what the change does to it, the step's
// buttons when a step writes it, and its lines (a diff for a file this change touches, the whole file for another).
import type { ReviewView, StepView } from "../../api/client";
import { useFile } from "../../api/queries";
import { Badge, type BadgeTone } from "../../ui/Badge";
import { fileKindHelp, stepDecisionHelp } from "./badgeHelp";
import { DiffLines } from "./DiffLines";
import styles from "./FileView.module.css";
import { StatusPill } from "./StatusPill";
import { useStepDecision } from "./useStepDecision";

type Props = {
  path: string; // "src/app/__init__.py"
  view: ReviewView; // for the step that writes the file, and the tests in it
};

type Kind = "new" | "changed" | "none";

const KIND: Record<Kind, { label: string; tone: BadgeTone }> = {
  new: { label: "New file", tone: "pass" },
  changed: { label: "Changed", tone: "warn" },
  none: { label: "Not in this change", tone: "gray" },
};

export function FileView({ path, view }: Props) {
  const file = useFile(path);
  const stepIndex = view.steps.findIndex((step) => step.file === path);
  const step = view.steps[stepIndex];
  const tests = view.tests.filter((test) => test.file === path);
  const testCount = tests.length;
  const aiFile = step?.ai_file ?? tests[0]?.ai_file; // undefined: not in this change
  const kind = file.data?.kind ?? "none";

  return (
    <section aria-label="File" className={styles.view}>
      <div className={styles.top}>
        <h2 className={styles.path}>{path}</h2>
        {file.data && (
          <>
            <Badge
              tone={KIND[kind].tone}
              help={fileKindHelp(kind, path, aiFile)}
            >
              {KIND[kind].label}
            </Badge>
            {file.data.kind !== null && (
              <span className={styles.stats}>
                <span className={styles.added}>+{file.data.added}</span>{" "}
                <span className={styles.removed}>−{file.data.removed}</span>
              </span>
            )}
          </>
        )}
      </div>
      {step !== undefined && <StepBlock step={step} number={stepIndex + 1} />}
      {testCount > 0 && (
        <div className={styles.note}>
          {testCount} tests in this file. Accept or reject each one in the Tests
          tab.
        </div>
      )}
      {file.isError && (
        <div role="alert" className={styles.empty}>
          {file.error.message}
        </div>
      )}
      {file.data &&
        (file.data.lines.length > 0 ? (
          <DiffLines
            path={path}
            lines={file.data.lines}
            isDiff={file.data.kind === "changed"}
          />
        ) : (
          <div className={styles.empty}>
            {file.data.note ?? "This file is empty."}
          </div>
        ))}
    </section>
  );
}

function StepBlock({ step, number }: { step: StepView; number: number }) {
  const decision = useStepDecision(step);
  return (
    <div className={styles.step}>
      <div className={styles.stepTop}>
        <span className={styles.stepTitle}>
          Step {number} · {step.title}
        </span>
        <StatusPill status={step.status} help={stepDecisionHelp(step)} />
        <span className={styles.spacer} />
        {decision.buttons}
      </div>
      {decision.notes}
      <div className={styles.purpose}>{step.purpose}</div>
    </div>
  );
}
