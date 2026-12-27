// One box of a flow (M38), as a React Flow node: a button named "3. Is there a pom.xml?", pressed when picked.
// start and end are pills, a step a box, a decision a diamond (drawn as SVG behind the text, so it keeps a border).
// The border says what the change did to the piece: new (accent), changed (dashed accent), same (grey: it was there).
// A new or changed box shows its purpose under its text, small and grey (M39). Arrows come in at the top, leave at
// the bottom.
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import type { FlowBox } from "../../api/client";
import styles from "./FlowNode.module.css";

export type FlowNodeData = {
  n: number; // 3: its place in the flow, from 1
  box: FlowBox;
  width: number;
  height: number;
  picked: boolean;
  onPick: (n: number) => void;
};

export type FlowBoxNode = Node<FlowNodeData, "box">;

export function FlowNode({ data }: NodeProps<FlowBoxNode>) {
  const { n, box, width, height } = data;
  return (
    <>
      <Handle
        type="target"
        position={Position.Top}
        className={styles.handle}
        isConnectable={false}
      />
      <button
        type="button"
        aria-label={`${n}. ${box.text}`}
        aria-description={box.purpose ?? undefined}
        aria-pressed={data.picked}
        className={styles.box}
        data-kind={box.kind}
        data-change={box.change}
        style={{ width, height }}
        onClick={() => data.onPick(n)}
      >
        {box.kind === "decision" && (
          <svg
            className={styles.diamond}
            viewBox={`0 0 ${width} ${height}`}
            aria-hidden="true"
          >
            <polygon
              points={`${width / 2},1 ${width - 1},${height / 2} ${width / 2},${height - 1} 1,${height / 2}`}
            />
          </svg>
        )}
        <span className={styles.number} aria-hidden="true">
          {n}
        </span>
        <span className={styles.text}>
          {box.text}
          {box.purpose && (
            <span className={styles.purpose}>
              <span aria-hidden="true">↳ </span>
              {box.purpose}
            </span>
          )}
        </span>
      </button>
      <Handle
        type="source"
        position={Position.Bottom}
        className={styles.handle}
        isConnectable={false}
      />
    </>
  );
}
