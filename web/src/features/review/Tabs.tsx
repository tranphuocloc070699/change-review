// The tab row: "Changes · 3", "Diagram", "Questions" (M38), and the open file's name when one is open (M12). The blue underline slides
// to the picked tab (motion layoutId, PLAN 2.9; it just jumps with reduced motion); a tab that appears pops in.
import { motion, useReducedMotion } from "motion/react";
import { SPRING } from "../../ui/spring";
import styles from "./Tabs.module.css";

export type TabId = "changes" | "diagram" | "questions" | "file";

type Props = {
  tabs: { id: TabId; label: string }[]; // [{id: "changes", label: "Changes · 3"}, ...]
  current: TabId;
  onPick: (id: TabId) => void;
};

export function Tabs({ tabs, current, onPick }: Props) {
  const still = useReducedMotion();
  return (
    <div role="tablist" aria-label="Review" className={styles.list}>
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          id={`tab-${tab.id}`}
          aria-selected={tab.id === current}
          aria-controls={`panel-${tab.id}`}
          className={styles.tab}
          onClick={() => onPick(tab.id)}
        >
          {tab.label}
          {tab.id === current && (
            <motion.span
              layoutId={still === true ? undefined : "tab-underline"}
              className={styles.underline}
              transition={SPRING}
            />
          )}
        </button>
      ))}
    </div>
  );
}
