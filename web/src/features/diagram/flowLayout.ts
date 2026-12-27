// Where each box of a flow goes on the Diagram tab (M38). Pure, so vitest checks it.
// A box's row (rank) is the longest path to it from a box with no arrow in, so every arrow points down. An arrow that
// closes a loop is left out while ranking (it still gets drawn, going back up). In a row, boxes sit under the boxes that
// lead to them, then in their order in the flow; each row is centered.

export const BOX_WIDTH = 220;
export const DIAMOND_WIDTH = 240; // a diamond's text sits in its middle half: it needs more room than a box
const GAP_X = 48;
const GAP_Y = 64;
const HEIGHTS = { start: 52, end: 52, step: 64, decision: 112 }; // px
const PURPOSE = 20; // px more for a box with a purpose line under its text (M39)

export type Kind = keyof typeof HEIGHTS;
export type Position = { x: number; y: number };
export type Placed = Position & { width: number; height: number };

/** {"pom": {x: 134, y: 232, width: 240, height: 112}}: each box's top-left corner and size. */
export function flowLayout(
  boxes: { id: string; kind: Kind; purpose?: string | null }[], // in the flow's order: the order they run
  arrows: { from: string; to: string }[],
): Map<string, Placed> {
  const ranks = rankBoxes(
    boxes.map((box) => box.id),
    arrows,
  );
  const rows = groupInRows(boxes, arrows, ranks);
  const kinds = new Map(boxes.map((box) => [box.id, box.kind]));
  const noted = new Set(
    boxes.filter((box) => box.purpose).map((box) => box.id),
  );
  const placed = new Map<string, Placed>();
  const widest = Math.max(...rows.map(rowWidth));
  let y = 0;
  for (const row of rows) {
    let x = (widest - rowWidth(row)) / 2; // a short row is centered under the widest one
    let tallest = 0;
    for (const id of row) {
      const kind = kinds.get(id) ?? "step";
      const height = HEIGHTS[kind] + (noted.has(id) ? PURPOSE : 0);
      const size = { width: widthOf(kind), height };
      placed.set(id, { x, y, ...size });
      x += size.width + GAP_X;
      tallest = Math.max(tallest, size.height);
    }
    // Boxes of a row share its middle line: a pill next to a diamond sits halfway down.
    for (const id of row) {
      const box = placed.get(id);
      if (box !== undefined) {
        box.y += (tallest - box.height) / 2;
      }
    }
    y += tallest + GAP_Y;
    followParents(row, arrows, placed);
  }
  return placed;

  function rowWidth(row: string[]): number {
    const widths = row.map((id) => widthOf(kinds.get(id) ?? "step"));
    return (
      widths.reduce((sum, width) => sum + width, 0) + GAP_X * (row.length - 1)
    );
  }
}

/** Each box's rank: 0 for a box no arrow comes into, else 1 + the highest rank of the boxes leading to it. */
export function rankBoxes(
  ids: string[],
  arrows: { from: string; to: string }[],
): Map<string, number> {
  const loops = loopArrows(ids, arrows);
  const before = new Map<string, string[]>(); // {"walk": ["pom"]}: the boxes with an arrow into it
  for (const arrow of arrows) {
    if (!loops.has(`${arrow.from}->${arrow.to}`)) {
      before.set(arrow.to, [...(before.get(arrow.to) ?? []), arrow.from]);
    }
  }
  const ranks = new Map<string, number>();

  function rank(id: string): number {
    const known = ranks.get(id);
    if (known !== undefined) {
      return known;
    }
    let highest = -1;
    for (const from of before.get(id) ?? []) {
      highest = Math.max(highest, rank(from));
    }
    ranks.set(id, highest + 1);
    return highest + 1;
  }

  for (const id of ids) {
    rank(id);
  }
  return ranks;
}

// The arrows that close a loop, {"c->a"}: walking the arrows from each box in the flow's order, an arrow back to a
// box still on the walk. Without them the arrows have no loop, so every box gets a rank.
function loopArrows(
  ids: string[],
  arrows: { from: string; to: string }[],
): Set<string> {
  const after = new Map<string, string[]>(); // {"pom": ["next", "walk"]}
  for (const arrow of arrows) {
    after.set(arrow.from, [...(after.get(arrow.from) ?? []), arrow.to]);
  }
  const loops = new Set<string>();
  const seen = new Set<string>();
  const onWalk = new Set<string>();

  function walk(id: string): void {
    seen.add(id);
    onWalk.add(id);
    for (const to of after.get(id) ?? []) {
      if (onWalk.has(to)) {
        loops.add(`${id}->${to}`);
      } else if (!seen.has(to)) {
        walk(to);
      }
    }
    onWalk.delete(id);
  }

  for (const id of ids) {
    if (!seen.has(id)) {
      walk(id);
    }
  }
  return loops;
}

// A row whose boxes all have a box above leading to them slides sideways under the middle of those boxes: "Test
// names, sorted" goes under "list_tests walks", not under the middle of the drawing.
function followParents(
  row: string[],
  arrows: { from: string; to: string }[],
  placed: Map<string, Placed>,
): void {
  const below = new Set(row);
  const parents: number[] = [];
  for (const arrow of arrows) {
    const from = placed.get(arrow.from);
    if (below.has(arrow.to) && from !== undefined && !below.has(arrow.from)) {
      parents.push(from.x + from.width / 2);
    }
  }
  const lonely = row.some(
    (id) => !arrows.some((arrow) => arrow.to === id && placed.has(arrow.from)),
  );
  if (parents.length === 0 || lonely) {
    return;
  }
  const boxes = row
    .map((id) => placed.get(id))
    .filter((box) => box !== undefined);
  const middle =
    boxes.reduce((sum, box) => sum + box.x + box.width / 2, 0) / boxes.length;
  const target = parents.reduce((sum, x) => sum + x, 0) / parents.length;
  for (const box of boxes) {
    box.x += target - middle;
  }
}

function widthOf(kind: Kind): number {
  return kind === "decision" ? DIAMOND_WIDTH : BOX_WIDTH;
}

// Rows from the top. In a row, a box goes under the middle of the boxes that lead to it (their places in the rows
// above); ties, and boxes with nothing above, keep the flow's order.
function groupInRows(
  boxes: { id: string }[],
  arrows: { from: string; to: string }[],
  ranks: Map<string, number>,
): string[][] {
  const rows: string[][] = [];
  for (const box of boxes) {
    const rank = ranks.get(box.id) ?? 0;
    while (rows.length <= rank) {
      rows.push([]);
    }
    rows[rank]?.push(box.id);
  }
  const column = new Map<string, number>(); // {"pom": 0.5}: where a box stands in its row, from 0 to 1
  for (const row of rows) {
    const order = new Map(row.map((id, place) => [id, place]));
    row.sort(
      (a, b) =>
        under(a) - under(b) || (order.get(a) ?? 0) - (order.get(b) ?? 0),
    );
    row.forEach((id, place) => column.set(id, (place + 0.5) / row.length));
  }
  return rows;

  // The middle of the boxes above that lead to `id`; 0.5 (the middle) when none is placed yet.
  function under(id: string): number {
    const above: number[] = [];
    for (const arrow of arrows) {
      const at = column.get(arrow.from);
      if (arrow.to === id && at !== undefined) {
        above.push(at);
      }
    }
    if (above.length === 0) {
      return 0.5;
    }
    return above.reduce((sum, at) => sum + at, 0) / above.length;
  }
}
