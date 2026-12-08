// The decision on a card, as a pill next to its title: Copied to project, Typed by hand, Rejected. Nothing while open.
// The pill pops in (Badge); on Undo it fades and shrinks out (motion's exit, PLAN 2.9), only fading with reduced motion.
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { StepView } from "../../api/client";
import { Badge, type BadgeTone, type HelpPart } from "../../ui/Badge";
import type { CardTone } from "../../ui/Card";

type Status = StepView["status"];

const PILL: Record<
  Exclude<Status, "open">,
  { label: string; tone: BadgeTone }
> = {
  // Says what Accept did, not only the decision (user, 2026-12-08).
  accepted: { label: "Copied to project", tone: "pass" },
  typed: { label: "Typed by hand", tone: "accent" },
  rejected: { label: "Rejected", tone: "fail" },
};

// The card's border says the decision at a glance.
export const TONE: Record<Status, CardTone> = {
  open: "open",
  accepted: "pass",
  typed: "accent",
  rejected: "fail",
};

const EXIT = { duration: 0.15 };

type Props = {
  status: Status;
  help: HelpPart[] | null; // what the decision did, with the files (badgeHelp.ts); null while open
};

export function StatusPill({ status, help }: Props) {
  const still = useReducedMotion();
  const pill = status === "open" ? null : PILL[status];
  return (
    <AnimatePresence initial={false}>
      {pill !== null && (
        <motion.span
          key={status}
          style={{ display: "inline-flex" }}
          exit={still === true ? { opacity: 0 } : { opacity: 0, scale: 0.9 }}
          transition={EXIT}
        >
          <Badge tone={pill.tone} help={help ?? undefined}>
            {pill.label}
          </Badge>
        </motion.span>
      )}
    </AnimatePresence>
  );
}
