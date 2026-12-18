// One file on the map (M18): a button named its path. Under the path: new / changed, how many of its
// questions you got right, and "nothing here imports it" (dashed) when no arrow goes in or out.
// A React Flow node: arrows leave from the bottom of the file that imports and end on top of the file it imports from.
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import type { MapFile } from "../../api/client";
import styles from "./FileBox.module.css";

export type FileBoxData = {
  path: string; // "src/app/maven.py"
  kind: MapFile["kind"]; // "new" or "changed"
  score: string | null; // "1 / 3 answered right"; null: no questions on this file
  alone: boolean; // no arrow in or out
  picked: boolean;
  note: string | null; // "could not read its imports (line 3)"
  onPick: (path: string) => void;
};

export type FileBoxNode = Node<FileBoxData, "file">;

export function FileBox({ data }: NodeProps<FileBoxNode>) {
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
        aria-label={data.path}
        aria-pressed={data.picked}
        className={styles.box}
        data-alone={data.alone || undefined}
        onClick={() => data.onPick(data.path)}
      >
        <span className={styles.path}>{data.path}</span>
        <span className={styles.facts}>
          <span>{data.kind}</span>
          {data.score !== null && <span>{data.score}</span>}
          {data.alone && <span>nothing here imports it</span>}
        </span>
        {data.note !== null && <span className={styles.note}>{data.note}</span>}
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
