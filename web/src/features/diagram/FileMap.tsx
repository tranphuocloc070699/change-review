// The left side of the Diagram tab (M18): the change's files as boxes and their imports as arrows, drawn by React Flow
// from mapLayout's positions (user, 2026-12-09: React Flow back, the plain SVG version is kept at the bottom, commented
// out). It opens zoomed to show the whole map, at most ZOOM (75%); the + / - / fit buttons glide in and out in small
// steps (ZoomButtons, round 7), and you
// drag to move around. The mouse wheel scrolls the page (hold Cmd to zoom with it). Grey everywhere; the picked file
// and its arrows blue. The arrows are also a visually hidden list, so a screen reader gets them as text.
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
import type { FileMap as FileMapData, QuestionView } from "../../api/client";
import { FileBox, type FileBoxNode } from "./FileBox";
import styles from "./FileMap.module.css";
import { BOX_HEIGHT, mapLayout } from "./mapLayout";

const NODE_TYPES = { file: FileBox };
const GREY = "var(--line-2)";
const BLUE = "var(--accent)";
const ZOOM = 0.75; // the most it opens at: small enough to see a few rows at once, big enough to read a path
const FIT = { padding: 0.1, maxZoom: ZOOM };
const ZOOM_STEP = 1.1; // each + or - click: 10%, so about 31 clicks from 20% to 200% (React Flow's own: 20%)
const GLIDE = { duration: 200 }; // ms each zoom glides, instead of jumping
const ROW = BOX_HEIGHT + 96; // a row of boxes and the gap under it (mapLayout's GAP_Y)

type Props = {
  map: FileMapData;
  questions: QuestionView[];
  picked: string | null;
  onPick: (path: string) => void;
};

export function FileMap({ map, questions, picked, onPick }: Props) {
  const paths = map.files.map((file) => file.path);
  const positions = mapLayout(paths, map.arrows);
  const linked = new Set(map.arrows.flatMap((arrow) => [arrow.from, arrow.to]));
  const nodes: FileBoxNode[] = map.files.map((file) => ({
    id: file.path,
    type: "file",
    position: positions.get(file.path) ?? { x: 0, y: 0 },
    data: {
      path: file.path,
      kind: file.kind,
      score: scoreText(file.path, questions),
      alone: !linked.has(file.path),
      picked: file.path === picked,
      note: file.note,
      onPick,
    },
  }));
  const edges: Edge[] = map.arrows.map((arrow) => {
    const color = arrow.from === picked || arrow.to === picked ? BLUE : GREY;
    return {
      id: `${arrow.from}->${arrow.to}`,
      source: arrow.from,
      target: arrow.to,
      label: arrow.names.join(", "),
      style: { stroke: color, strokeWidth: 1.5 },
      markerEnd: { type: MarkerType.ArrowClosed, color },
      labelBgStyle: { fill: "var(--bg)" },
      labelStyle: { fill: "var(--mute)", fontFamily: "var(--font-mono)" },
      zIndex: color === BLUE ? 1 : 0, // blue arrows lie on top of grey ones they cross
    };
  });
  const rows = new Set([...positions.values()].map((position) => position.y))
    .size;

  return (
    <section aria-labelledby="map-title" className={styles.map}>
      <h3 id="map-title" className={styles.title}>
        How the files connect
      </h3>
      <p className={styles.subtitle}>
        An arrow means "imports from". Click a file to open it on the right.
        Zoom with + and -, drag to move.
      </p>
      <div
        className={styles.flow}
        style={{ height: Math.min(560, rows * ROW * ZOOM + 80) }}
      >
        <ReactFlow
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
      <ul aria-label="Imports" className={styles.hidden}>
        {map.arrows.map((arrow) => (
          <li key={`${arrow.from}->${arrow.to}`}>
            {arrow.from} imports {arrow.names.join(", ")} from {arrow.to}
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

/** "1 / 3 answered right", or null when the file has no questions. */
export function scoreText(
  path: string,
  questions: QuestionView[],
): string | null {
  const own = questions.filter((question) => question.file === path);
  if (own.length === 0) {
    return null;
  }
  const right = own.filter((question) => question.last?.right === true).length;
  return `${right} / ${own.length} answered right`;
}

// The plain SVG map, kept on purpose (user, 2026-12-09: React Flow back, with zoom). It had no zoom: the drawing shrank
// to fit, down to 80%, then scrolled sideways. To bring it back: put these lines back in place of the React Flow FileMap
// above, drop FileBox's handles, and put back the SVG rules commented out in FileMap.module.css.
//
// import type { FileMap as FileMapData, QuestionView } from "../../api/client";
// import { FileBox } from "./FileBox";
// import styles from "./FileMap.module.css";
// import { BOX_HEIGHT, BOX_WIDTH, mapLayout, type Position } from "./mapLayout";
//
// const PAD = 24; // empty space around the drawing, so arrow heads and box borders are not cut
// const MIN_SCALE = 0.8; // smaller than this, the paths get too small to read: the map scrolls sideways instead
// const BEND = 40; // how far an arrow leaves a box straight down (and comes into one straight down) before it curves
//
// type Props = {
//   map: FileMapData;
//   questions: QuestionView[];
//   picked: string | null;
//   onPick: (path: string) => void;
// };
//
// export function FileMap({ map, questions, picked, onPick }: Props) {
//   const paths = map.files.map((file) => file.path);
//   const positions = mapLayout(paths, map.arrows);
//   const linked = new Set(map.arrows.flatMap((arrow) => [arrow.from, arrow.to]));
//   const corners = [...positions.values()];
//   const width =
//     Math.max(BOX_WIDTH, ...corners.map((at) => at.x + BOX_WIDTH)) + 2 * PAD;
//   const height =
//     Math.max(BOX_HEIGHT, ...corners.map((at) => at.y + BOX_HEIGHT)) + 2 * PAD;
//   // Blue arrows are drawn last, so they lie on top of grey ones they cross.
//   const arrows = [...map.arrows].sort(
//     (a, b) => Number(touches(a, picked)) - Number(touches(b, picked)),
//   );
//
//   return (
//     <section aria-labelledby="map-title" className={styles.map}>
//       <h3 id="map-title" className={styles.title}>
//         How the files connect
//       </h3>
//       <p className={styles.subtitle}>
//         An arrow means "imports from". Click a file to open it on the right.
//       </p>
//       <div className={styles.scroll}>
//         <svg
//           className={styles.drawing}
//           viewBox={`${-PAD} ${-PAD} ${width} ${height}`}
//           style={{ maxWidth: width, minWidth: width * MIN_SCALE }}
//         >
//           <defs>
//             {/* One arrow head per color: a marker can't take the color of the line it ends. */}
//             <ArrowHead id="head-grey" className={styles.headGrey} />
//             <ArrowHead id="head-blue" className={styles.headBlue} />
//           </defs>
//           {arrows.map((arrow) => {
//             const from = positions.get(arrow.from);
//             const to = positions.get(arrow.to);
//             if (from === undefined || to === undefined) {
//               return null;
//             }
//             const blue = touches(arrow, picked);
//             const line = arrowLine(from, to);
//             return (
//               <g
//                 key={`${arrow.from}->${arrow.to}`}
//                 className={blue ? styles.arrowBlue : styles.arrow}
//                 aria-hidden="true"
//               >
//                 <path
//                   d={line.d}
//                   markerEnd={`url(#${blue ? "head-blue" : "head-grey"})`}
//                 />
//                 <text
//                   x={line.middle.x}
//                   y={line.middle.y}
//                   className={styles.label}
//                 >
//                   {arrow.names.join(", ")}
//                 </text>
//               </g>
//             );
//           })}
//           {map.files.map((file) => {
//             const at = positions.get(file.path) ?? { x: 0, y: 0 };
//             return (
//               // An HTML button in the drawing: it wraps a long path, takes focus and works with the keyboard.
//               <foreignObject
//                 key={file.path}
//                 x={at.x}
//                 y={at.y}
//                 width={BOX_WIDTH}
//                 height={BOX_HEIGHT}
//                 className={styles.slot}
//               >
//                 <FileBox
//                   data={{
//                     path: file.path,
//                     kind: file.kind,
//                     score: scoreText(file.path, questions),
//                     alone: !linked.has(file.path),
//                     picked: file.path === picked,
//                     note: file.note,
//                     onPick,
//                   }}
//                 />
//               </foreignObject>
//             );
//           })}
//         </svg>
//       </div>
//       <ul aria-label="Imports" className={styles.hidden}>
//         {map.arrows.map((arrow) => (
//           <li key={`${arrow.from}->${arrow.to}`}>
//             {arrow.from} imports {arrow.names.join(", ")} from {arrow.to}
//           </li>
//         ))}
//       </ul>
//     </section>
//   );
// }
//
// function ArrowHead({ id, className }: { id: string; className?: string }) {
//   return (
//     <marker
//       id={id}
//       viewBox="0 0 10 10"
//       refX="9"
//       refY="5"
//       markerWidth="8"
//       markerHeight="8"
//       orient="auto-start-reverse"
//     >
//       <path d="M 0 0 L 10 5 L 0 10 z" className={className} />
//     </marker>
//   );
// }
//
// function touches(
//   arrow: { from: string; to: string },
//   picked: string | null,
// ): boolean {
//   return arrow.from === picked || arrow.to === picked;
// }
//
// /** An arrow from the bottom middle of the file that imports to the top middle of the file it imports from, and the
//  * point halfway along it for the label. {x: 0, y: 0} -> {x: 296, y: 168}: "M 120 72 C 120 112, 416 128, 416 168". */
// export function arrowLine(
//   from: Position,
//   to: Position,
// ): { d: string; middle: Position } {
//   const start = { x: from.x + BOX_WIDTH / 2, y: from.y + BOX_HEIGHT };
//   const end = { x: to.x + BOX_WIDTH / 2, y: to.y };
//   const d = `M ${start.x} ${start.y} C ${start.x} ${start.y + BEND}, ${end.x} ${end.y - BEND}, ${end.x} ${end.y}`;
//   // Halfway (t = 0.5) the two bends cancel out, so the middle is halfway between the ends.
//   const middle = { x: (start.x + end.x) / 2, y: (start.y + end.y) / 2 };
//   return { d, middle };
// }
