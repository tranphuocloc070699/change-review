// A workflow question's steps (M18, "order the steps"): a list you put in order, by dragging a step's grip or with its
// up/down buttons (the keyboard way). `order` holds the shown steps' places: [2, 0, 1] = the 3rd step first.
// motion's Reorder slides the other steps out of the way while you drag.
import { ArrowDown, ArrowUp, GripVertical } from "lucide-react";
import { Reorder, useDragControls } from "motion/react";
import { InlineMarkdown } from "../../ui/InlineMarkdown";
import type { Verdict } from "./QuestionCard";
import styles from "./WorkflowSteps.module.css";

type Props = {
  steps: string[]; // the steps as the server shows them, shuffled
  order: number[]; // [2, 0, 1]
  onOrder: (order: number[]) => void;
  verdict?: Verdict; // after a Check: the list gets a green or red edge
};

export function WorkflowSteps({ steps, order, onOrder, verdict }: Props) {
  function move(from: number, to: number): void {
    const next = [...order];
    const [place] = next.splice(from, 1);
    if (place === undefined) {
      return;
    }
    next.splice(to, 0, place);
    onOrder(next);
  }

  return (
    <div className={styles.wrap}>
      <p className={styles.hint}>Put the steps in the order they run</p>
      <Reorder.Group
        as="ol"
        axis="y"
        values={order}
        onReorder={onOrder}
        aria-label="Steps"
        className={styles.steps}
        data-verdict={verdict}
      >
        {order.map((place, index) => (
          <Step
            key={place}
            place={place}
            text={steps[place] ?? ""}
            number={index + 1}
            onUp={index > 0 ? () => move(index, index - 1) : null}
            onDown={
              index < order.length - 1 ? () => move(index, index + 1) : null
            }
          />
        ))}
      </Reorder.Group>
    </div>
  );
}

type StepProps = {
  place: number;
  text: string;
  number: number; // 1: where it stands now
  onUp: (() => void) | null; // null: it is first already
  onDown: (() => void) | null;
};

function Step({ place, text, number, onUp, onDown }: StepProps) {
  const drag = useDragControls(); // the drag starts from the grip only, so the buttons stay clickable
  return (
    <Reorder.Item
      value={place}
      dragListener={false}
      dragControls={drag}
      className={styles.step}
      whileDrag={{ scale: 1.02 }}
    >
      <span
        className={styles.grip}
        aria-hidden="true"
        onPointerDown={(event) => drag.start(event)}
      >
        <GripVertical size={16} strokeWidth={1.75} />
      </span>
      <span className={styles.number}>{number}</span>
      <span className={styles.text}>
        <InlineMarkdown text={text} />
      </span>
      <button
        type="button"
        className={styles.move}
        aria-label="Move up"
        disabled={onUp === null}
        onClick={() => onUp?.()}
      >
        <ArrowUp size={16} strokeWidth={1.75} aria-hidden="true" />
      </button>
      <button
        type="button"
        className={styles.move}
        aria-label="Move down"
        disabled={onDown === null}
        onClick={() => onDown?.()}
      >
        <ArrowDown size={16} strokeWidth={1.75} aria-hidden="true" />
      </button>
    </Reorder.Item>
  );
}
