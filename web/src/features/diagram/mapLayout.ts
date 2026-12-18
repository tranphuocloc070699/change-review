// Where each file's box goes on the Diagram tab's map (M18). Pure, so vitest checks it.
// Rank 0 = imports nothing in the change; else 1 + the highest rank it imports. A higher rank is a higher row, so an
// arrow ("imports from") points down. Files with no arrow at all go in a last row at the bottom.

export const BOX_WIDTH = 240;
export const BOX_HEIGHT = 72;
const GAP_X = 56;
const GAP_Y = 96;

export type Position = { x: number; y: number };

/** The top-left corner of each file's box: {"src/app/maven.py": {x: 148, y: 168}}. Files keep their order in a row. */
export function mapLayout(
  files: string[], // map order: the change's files, as GET /api/map lists them
  arrows: { from: string; to: string }[],
): Map<string, Position> {
  const ranks = rankFiles(files, arrows);
  const rows = groupInRows(files, arrows, ranks);
  const widest = Math.max(1, ...rows.map((row) => row.length));
  const positions = new Map<string, Position>();
  rows.forEach((row, rowIndex) => {
    // Center a short row under the widest one.
    const indent = ((widest - row.length) * (BOX_WIDTH + GAP_X)) / 2;
    row.forEach((path, column) => {
      positions.set(path, {
        x: indent + column * (BOX_WIDTH + GAP_X),
        y: rowIndex * (BOX_HEIGHT + GAP_Y),
      });
    });
  });
  return positions;
}

/** Each file's rank. An import cycle is cut at the first edge that leads back to a file still being ranked. */
export function rankFiles(
  files: string[],
  arrows: { from: string; to: string }[],
): Map<string, number> {
  const imports = new Map<string, string[]>();
  for (const arrow of arrows) {
    imports.set(arrow.from, [...(imports.get(arrow.from) ?? []), arrow.to]);
  }
  const ranks = new Map<string, number>();
  const onPath = new Set<string>();

  function rank(path: string): number {
    const known = ranks.get(path);
    if (known !== undefined) {
      return known;
    }
    onPath.add(path);
    let highest = -1;
    for (const target of imports.get(path) ?? []) {
      if (onPath.has(target)) {
        continue; // the cycle's closing edge: cut
      }
      highest = Math.max(highest, rank(target));
    }
    onPath.delete(path);
    ranks.set(path, highest + 1);
    return highest + 1;
  }

  for (const path of files) {
    rank(path);
  }
  return ranks;
}

// Rows from top to bottom: the highest rank first, rank 0 last, then the files with no arrows.
function groupInRows(
  files: string[],
  arrows: { from: string; to: string }[],
  ranks: Map<string, number>,
): string[][] {
  const linked = new Set<string>();
  for (const arrow of arrows) {
    linked.add(arrow.from);
    linked.add(arrow.to);
  }
  const top = Math.max(
    0,
    ...files
      .filter((path) => linked.has(path))
      .map((path) => ranks.get(path) ?? 0),
  );
  const rows: string[][] = [];
  for (let rank = top; rank >= 0; rank--) {
    const row = files.filter(
      (path) => linked.has(path) && ranks.get(path) === rank,
    );
    if (row.length > 0) {
      rows.push(row);
    }
  }
  const alone = files.filter((path) => !linked.has(path));
  if (alone.length > 0) {
    rows.push(alone);
  }
  return rows;
}
