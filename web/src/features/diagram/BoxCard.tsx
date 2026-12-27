// The right side of the Diagram tab (M38): the picked box of the flow. What it is (step, decision …) and what the
// change did to it, its text, why it is there, which boxes lead to it and where it goes next (each a button that picks
// that box), and where its code is, with `Show the code`.
import { Code2 } from "lucide-react";
import type { Flow } from "../../api/client";
import { Button } from "../../ui/Button";
import { InlineMarkdown } from "../../ui/InlineMarkdown";
import styles from "./BoxCard.module.css";

const KIND = { start: "Start", step: "Step", decision: "Decision", end: "End" };
const CHANGE = {
  new: "New in this change",
  changed: "Changed",
  same: "Already there",
};

type Props = {
  flow: Flow;
  n: number; // 3: the box's place, from 1
  onPick: (n: number) => void;
  onShowCode: (path: string, lines: [number, number]) => void;
};

export function BoxCard({ flow, n, onPick, onShowCode }: Props) {
  const box = flow.boxes[n - 1];
  if (box === undefined) {
    return null;
  }
  const placeOf = new Map(flow.boxes.map((one, index) => [one.id, index + 1]));
  const comesFrom = flow.arrows.filter((arrow) => arrow.to === box.id);
  const leadsTo = flow.arrows.filter((arrow) => arrow.from === box.id);
  // [7, 8]; a box with a file but no lines opens the file at its top.
  const first = box.lines?.[0] ?? 1;
  const lines: [number, number] = [first, box.lines?.[1] ?? first];

  function link(id: string, label: string | null | undefined) {
    const place = placeOf.get(id) ?? 0;
    const text = flow.boxes[place - 1]?.text ?? id;
    return (
      <li key={`${id}-${label ?? ""}`}>
        <button
          type="button"
          className={styles.link}
          onClick={() => onPick(place)}
        >
          {place}. {text}
        </button>
        {label ? <span className={styles.label}> · {label}</span> : null}
      </li>
    );
  }

  return (
    <section aria-label={`Box ${n}`} className={styles.card}>
      <p className={styles.kind}>
        {KIND[box.kind]} {n} ·{" "}
        <span data-change={box.change}>{CHANGE[box.change]}</span>
      </p>
      <h3 className={styles.text}>{box.text}</h3>
      <h4 className={styles.heading}>Why</h4>
      <p className={styles.why}>
        <InlineMarkdown text={box.why} />
      </p>
      {comesFrom.length > 0 && (
        <>
          <h4 className={styles.heading}>Comes from</h4>
          <ul className={styles.links}>
            {comesFrom.map((arrow) => link(arrow.from, arrow.label))}
          </ul>
        </>
      )}
      {leadsTo.length > 0 && (
        <>
          <h4 className={styles.heading}>Leads to</h4>
          <ul className={styles.links}>
            {leadsTo.map((arrow) => link(arrow.to, arrow.label))}
          </ul>
        </>
      )}
      {box.file ? (
        <div className={styles.code}>
          <code className={styles.where}>
            {box.file}
            {box.lines ? `:${lines[0]}-${lines[1]}` : ""}
          </code>
          <Button
            look="soft"
            icon={<Code2 size={16} strokeWidth={1.75} aria-hidden="true" />}
            onClick={() => onShowCode(box.file ?? "", lines)}
          >
            Show the code
          </Button>
        </div>
      ) : (
        <p className={styles.none}>
          Not a piece of code: what happens around it.
        </p>
      )}
    </section>
  );
}
