// The files panel's rows (M12): the flat list from GET /api/files -> the visible tree rows, folders first.
// "Changed only" keeps the change's files and their folders, and opens those folders unless you closed one.
import type { FileEntry } from "../../api/client";

export type FileKind = NonNullable<FileEntry["kind"]>; // "new" | "changed" | "deleted"

export type TreeRow = {
  path: string; // "src/app" or "src/app/maven.py"
  name: string; // "app" or "maven.py"
  depth: number; // 0 at the top
  isDir: boolean;
  open: boolean; // folders only
  kind: FileKind | null; // files only: the change's mark
  hidesChanges: boolean; // a closed folder with changed files inside: it gets a dot
};

type Folder = { folders: Map<string, Folder>; files: FileEntry[] };

/** Expanded: what you opened or closed by hand ({"src": true}). */
export function treeRows(
  files: FileEntry[],
  expanded: Record<string, boolean>,
  changedOnly: boolean,
): TreeRow[] {
  const root = buildTree(files);
  const touchedFolders = foldersOfTouched(files);
  const rows: TreeRow[] = [];

  function walk(folder: Folder, prefix: string, depth: number): void {
    for (const name of [...folder.folders.keys()].sort(byName)) {
      const path = prefix + name; // "src/app"
      if (changedOnly && !touchedFolders.has(path)) {
        continue;
      }
      const open = changedOnly
        ? expanded[path] !== false
        : expanded[path] === true;
      rows.push({
        path,
        name,
        depth,
        isDir: true,
        open,
        kind: null,
        hidesChanges: !open && touchedFolders.has(path),
      });
      const inner = folder.folders.get(name);
      if (open && inner !== undefined) {
        walk(inner, `${path}/`, depth + 1);
      }
    }
    const sorted = [...folder.files].sort((a, b) => byName(a.path, b.path));
    for (const file of sorted) {
      if (changedOnly && file.kind === null) {
        continue;
      }
      rows.push({
        path: file.path,
        name: file.path.split("/").pop() ?? file.path,
        depth,
        isDir: false,
        open: false,
        kind: file.kind,
        hidesChanges: false,
      });
    }
  }

  walk(root, "", 0);
  return rows;
}

const MOST_STAGGERED = 10; // the 30th row of a big folder starts with the 11th

/**
 * M14: how long each row waits before it drops in, in steps of --stagger-row. The rows inside the folder you just
 * opened ("src") count 0, 1, 2 …; every other row is 0 (it is already there, or the whole tree just loaded).
 * Rows of "src", opened: [docs 0, src 0, app 0, maven.py 1, util.py 2, tests 0].
 */
export function dropOrder(rows: TreeRow[], opened: string | null): number[] {
  const order: number[] = [];
  let next = 0;
  for (const row of rows) {
    if (opened !== null && row.path.startsWith(`${opened}/`)) {
      order.push(Math.min(next, MOST_STAGGERED));
      next += 1;
    } else {
      order.push(0);
    }
  }
  return order;
}

function buildTree(files: FileEntry[]): Folder {
  const root: Folder = { folders: new Map(), files: [] };
  for (const file of files) {
    const parts = file.path.split("/"); // ["src", "app", "maven.py"]
    let folder = root;
    for (const part of parts.slice(0, -1)) {
      let inner = folder.folders.get(part);
      if (inner === undefined) {
        inner = { folders: new Map(), files: [] };
        folder.folders.set(part, inner);
      }
      folder = inner;
    }
    folder.files.push(file);
  }
  return root;
}

// "src/app/maven.py" touched -> {"src", "src/app"}
function foldersOfTouched(files: FileEntry[]): Set<string> {
  const folders = new Set<string>();
  for (const file of files) {
    if (file.kind === null) {
      continue;
    }
    const parts = file.path.split("/");
    for (let end = 1; end < parts.length; end++) {
      folders.add(parts.slice(0, end).join("/"));
    }
  }
  return folders;
}

function byName(a: string, b: string): number {
  return a.localeCompare(b);
}
