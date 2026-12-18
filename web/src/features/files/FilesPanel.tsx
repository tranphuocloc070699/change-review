// The left column (M12): the project's files as a tree, the change's files marked (+ new, ~ changed, − deleted; the
// icon next to "Changed only" says so in a popover). Picking a
// file opens it in the middle (App keeps which one). "Changed only" keeps the change's files.
// Motion (M14): a folder's chevron turns and its rows drop in one after another; the blue highlight slides to the
// file you pick (motion layoutId, like the tab underline; it just jumps with reduced motion).
// M26: a file that just changed on disk outside the page lights up for a moment (`changed`, from App).
import { ChevronRight, File, Folder, Info } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useState } from "react";
import { useFiles } from "../../api/queries";
import { HOVER_MS, Popover } from "../../ui/Popover";
import { ResizeEdge } from "../../ui/ResizeEdge";
import { SPRING } from "../../ui/spring";
import styles from "./FilesPanel.module.css";
import { dropOrder, treeRows, type FileKind, type TreeRow } from "./tree";

type Props = {
  selected: string | null; // "src/app/maven.py": the file open in the middle
  onPick: (path: string) => void;
  changed?: string[]; // ["src/app/maven.py"]: changed outside the page a moment ago (M26)
};

const WIDTH = { start: 260, min: 200, max: 640 };
const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;
// The mark after a changed file's name, and its color class.
const MARK: Record<FileKind, { sign: string; className: string | undefined }> = {
  new: { sign: "+", className: styles.new },
  changed: { sign: "~", className: styles.changed },
  deleted: { sign: "−", className: styles.deleted }, // still listed, so you can open what it had (PLAN M27)
};

export function FilesPanel({ selected, onPick, changed = [] }: Props) {
  const files = useFiles();
  const [width, setWidth] = useState(WIDTH.start);
  const [changedOnly, setChangedOnly] = useState(false);
  // What you opened or closed by hand: {"src": true}. A folder you never touched follows the default.
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  // The folder you opened last ("src"): its rows drop in one after another.
  const [opened, setOpened] = useState<string | null>(null);
  const still = useReducedMotion();
  const rows = files.data ? treeRows(files.data.files, expanded, changedOnly) : [];
  const order = dropOrder(rows, opened);

  function click(row: TreeRow): void {
    if (row.isDir) {
      setExpanded({ ...expanded, [row.path]: !row.open });
      setOpened(row.open ? null : row.path);
      return;
    }
    onPick(row.path);
  }

  return (
    <div className={styles.frame}>
      <nav
        aria-label="Project files"
        className={styles.panel}
        style={{ width }}
      >
        <div className={styles.top}>
          <div className={styles.title}>Files</div>
          <div className={styles.count}>
            {files.data?.touched_count ?? 0} files in this change
          </div>
          <div className={styles.controls}>
            <label className={styles.only}>
              <input
                type="checkbox"
                checked={changedOnly}
                onChange={(event) => setChangedOnly(event.target.checked)}
              />
              Changed only
            </label>
            {/* What the marks mean, behind a small icon (round 7), so the header stays short */}
            <Popover
              delay={HOVER_MS}
              openOnClick
              trigger={(tipId) => (
                <button
                  type="button"
                  className={styles.help}
                  aria-label="What +, ~ and − mean"
                  aria-describedby={tipId}
                >
                  <Info {...ICON} size={14} />
                </button>
              )}
            >
              <span className={styles.legend}>
                <span>
                  <b className={styles.new}>+</b> new file
                </span>
                <span>
                  <b className={styles.changed}>~</b> changed file
                </span>
                <span>
                  <b className={styles.deleted}>−</b> deleted file
                </span>
              </span>
            </Popover>
          </div>
        </div>
        {/* layoutScroll: the highlight's slide is measured inside this scrolling box */}
        <motion.div layoutScroll className={styles.rows}>
          {files.isError && (
            <p role="alert" className={styles.error}>
              {files.error.message}
            </p>
          )}
          {rows.map((row, index) => (
            <button
              key={row.path}
              type="button"
              className={styles.row}
              style={{
                paddingLeft: 6 + row.depth * 14,
                animationDelay: `calc(${order[index] ?? 0} * var(--stagger-row))`,
              }}
              title={row.path}
              aria-expanded={row.isDir ? row.open : undefined}
              aria-current={row.path === selected ? "true" : undefined}
              data-touched={row.kind !== null || undefined}
              data-changed={changed.includes(row.path) || undefined}
              onClick={() => click(row)}
            >
              {row.path === selected && (
                <motion.span
                  layoutId={still === true ? undefined : "file-current"}
                  className={styles.current}
                  transition={SPRING}
                />
              )}
              {row.isDir ? (
                <>
                  {/* one chevron that turns (CSS), so the turn can play */}
                  <ChevronRight {...ICON} size={14} className={styles.chevron} />
                  <Folder {...ICON} />
                </>
              ) : (
                <>
                  <span className={styles.indent} />
                  <File {...ICON} />
                </>
              )}
              <span className={styles.name}>{row.name}</span>
              {row.kind !== null && (
                <span aria-hidden="true" className={MARK[row.kind].className}>
                  {MARK[row.kind].sign}
                </span>
              )}
              {row.hidesChanges && (
                <span aria-hidden="true" className={styles.dot}>
                  •
                </span>
              )}
            </button>
          ))}
        </motion.div>
      </nav>
      <ResizeEdge
        label="Resize the files panel"
        grows="right"
        width={width}
        min={WIDTH.min}
        max={WIDTH.max}
        onWidth={setWidth}
      />
    </div>
  );
}
