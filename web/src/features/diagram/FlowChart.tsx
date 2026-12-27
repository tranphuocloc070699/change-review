// The left side of the Diagram tab (M38): how one feature runs, as numbered boxes and arrows top to bottom, drawn by
// React Flow from flowLayout's positions. It opens zoomed to show the whole flow, at most ZOOM (100%); the + / - / fit
// buttons glide in small steps (round 7), and you drag to move around. Arrows are grey; the picked box's arrows blue.
// The arrows are also a visually hidden list, so a screen reader gets them as text. On top, "Why this change": what was
// wrong before and what happens now (M39), so the boxes are read as the answer to a problem.
import {
  ControlButton,
  Controls,
  MarkerType,
  ReactFlow,
  useReactFlow,
  type Edge,
} from "@xyflow/react";
import { Maximize, Minus, Plus } from "lucide-react";
import "@xyflow/react/dist/style.css";
import type { Flow } from "../../api/client";
import styles from "./FlowChart.module.css";
import { flowLayout } from "./flowLayout";
import { FlowNode, type FlowBoxNode } from "./FlowNode";

const NODE_TYPES = { box: FlowNode };
const GREY = "var(--line-2)";
const BLUE = "var(--accent)";
const ZOOM = 1; // the most it opens at: a short flow at its real size
const FIT = { padding: 0.12, maxZoom: ZOOM };
const ZOOM_STEP = 1.1; // each + or - click: 10%
const GLIDE = { duration: 200 }; // ms each zoom glides, instead of jumping

type Props = {
  flow: Flow;
  picked: number; // 3: the picked box's place, from 1
  onPick: (n: number) => void;
};

export function FlowChart({ flow, picked, onPick }: Props) {
  const placed = flowLayout(flow.boxes, flow.arrows);
  const pickedId = flow.boxes[picked - 1]?.id;
  const textOf = new Map(flow.boxes.map((box) => [box.id, box.text]));
  const nodes: FlowBoxNode[] = flow.boxes.map((box, index) => {
    const at = placed.get(box.id) ?? { x: 0, y: 0, width: 220, height: 64 };
    return {
      id: box.id,
      type: "box",
      position: { x: at.x, y: at.y },
      data: {
        n: index + 1,
        box,
        width: at.width,
        height: at.height,
        picked: index + 1 === picked,
        onPick,
      },
    };
  });
  const edges: Edge[] = flow.arrows.map((arrow, index) => {
    const color =
      arrow.from === pickedId || arrow.to === pickedId ? BLUE : GREY;
    return {
      id: `${index}:${arrow.from}->${arrow.to}`,
      source: arrow.from,
      target: arrow.to,
      type: "smoothstep", // right angles with soft corners, like the user's picture
      label: arrow.label ?? undefined,
      style: { stroke: color, strokeWidth: 1.5 },
      markerEnd: { type: MarkerType.ArrowClosed, color },
      labelBgStyle: { fill: "var(--bg)" },
      labelStyle: { fill: "var(--mute)", fontSize: 12 },
      zIndex: color === BLUE ? 1 : 0, // blue arrows lie on top of grey ones they cross
    };
  });
  const bottom = Math.max(
    0,
    ...[...placed.values()].map((at) => at.y + at.height),
  );

  return (
    <section aria-labelledby="flow-title" className={styles.chart}>
      <h3 id="flow-title" className={styles.title}>
        How it flows
      </h3>
      <p className={styles.subtitle}>
        Click a box to see why it is there. Zoom with + and -, drag to move.
      </p>
      {(flow.before || flow.after) && (
        <dl aria-label="Why this change" className={styles.purpose}>
          {flow.before && (
            <div>
              <dt>Before</dt>
              <dd>{flow.before}</dd>
            </div>
          )}
          {flow.after && (
            <div>
              <dt>Now</dt>
              <dd>{flow.after}</dd>
            </div>
          )}
        </dl>
      )}
      <ul aria-label="What the borders mean" className={styles.legend}>
        <li data-change="new">new in this change</li>
        <li data-change="changed">changed</li>
        <li data-change="same">already there</li>
      </ul>
      <div
        className={styles.flow}
        style={{ height: Math.min(640, bottom + 96) }}
      >
        <ReactFlow
          // a new key per flow: React Flow fits the view again when you pick another feature
          key={flow.boxes.map((box) => box.id).join(" ")}
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          fitView
          fitViewOptions={FIT}
          minZoom={0.2}
          maxZoom={2}
          zoomOnScroll={false}
          preventScrolling={false}
        >
          <Controls
            showZoom={false}
            showFitView={false}
            showInteractive={false}
          >
            <ZoomButtons />
          </Controls>
        </ReactFlow>
      </div>
      <ul aria-label="Arrows" className={styles.hidden}>
        {flow.arrows.map((arrow, index) => (
          <li key={`${index}:${arrow.from}->${arrow.to}`}>
            {textOf.get(arrow.from)} → {textOf.get(arrow.to)}
            {arrow.label ? ` (${arrow.label})` : ""}
          </li>
        ))}
      </ul>
    </section>
  );
}

// Our own + / - / fit buttons, with React Flow's names (Zoom In, Zoom Out, Fit View): smaller steps that glide.
function ZoomButtons() {
  const flow = useReactFlow();
  return (
    <>
      <ControlButton
        aria-label="Zoom In"
        title="Zoom In"
        onClick={() => void flow.zoomTo(flow.getZoom() * ZOOM_STEP, GLIDE)}
      >
        <Plus aria-hidden="true" />
      </ControlButton>
      <ControlButton
        aria-label="Zoom Out"
        title="Zoom Out"
        onClick={() => void flow.zoomTo(flow.getZoom() / ZOOM_STEP, GLIDE)}
      >
        <Minus aria-hidden="true" />
      </ControlButton>
      <ControlButton
        aria-label="Fit View"
        title="Fit View"
        onClick={() => void flow.fitView({ ...FIT, ...GLIDE })}
      >
        <Maximize aria-hidden="true" />
      </ControlButton>
    </>
  );
}
