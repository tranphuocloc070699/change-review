// One file's rows in the file view (M12): line numbers, the sign, and the code with syntax colors (M11). In a diff
// the old side (base) and the new side (after) are colored apart (a string opened on one side stays open only there), and
// unchanged lines are faded so the changes stand out. A changed file with no + or - row gets one number column.
// M18: `marked` lines (a question's link) get a blue background, and the first one scrolls into view. Every row spans
// one grid as wide as the longest line, so a row's color covers the full scroll width.
// Round 6: a line with a note gets a small dot before its number; hover, focus or a click on it opens the note.
import { useEffect, useRef } from "react";
import type { DiffLine, LineNote } from "../../api/client";
import { TokenSpans } from "../../ui/Code";
import { InlineMarkdown } from "../../ui/InlineMarkdown";
import { languageOf, useTokens, type TokenLines } from "../../ui/highlight";
import { HOVER_MS, Popover } from "../../ui/Popover";
import styles from "./DiffLines.module.css";


type Props = {
  path: string; // "src/app/maven.py": picks the language
  lines: DiffLine[];
  isDiff: boolean; // a changed or deleted file: show the old line numbers and fade unchanged lines
  notes: LineNote[]; // the line notes of this file; [] for none
  marked: [number, number] | null; // [11, 14]: lines of the new side to mark
};

export function DiffLines({ path, lines, isDiff, notes, marked }: Props) {
  const language = languageOf(path);
  // The two whole texts, rebuilt from the rows: " " and "-" rows are the old side, " " and "+" the new side.
  const oldTokens = useTokens(sideText(lines, "-"), language);
  const newTokens = useTokens(sideText(lines, "+"), language);
  const box = useRef<HTMLDivElement>(null);
  // The old numbers only matter when a row was added or removed: with none, both columns say the same.
  const twoSides = isDiff && lines.some((line) => line.sign !== " ");
  const noteOf = new Map(notes.map((note) => [note.line, note]));
  const hasNotes = notes.length > 0; // only then the rows get a dot column

  useEffect(() => {
    if (marked === null) {
      return;
    }
    // Scrolling is a DOM effect, not state: bring the first marked line to the middle of the view.
    box.current?.querySelector(`[data-line="${marked[0]}"]`)?.scrollIntoView({ block: "center" });
  }, [marked]);

  return (
    // A group named "Code": the rows of the file view and of a file card (M25), found by that name.
    <div ref={box} role="group" aria-label="Code" className={styles.box}>
      <div className={styles.rows}>
        {lines.map((line, index) => {
          // A note sits on the row whose `new` number is its line; "-" rows get none.
          const note = line.sign !== "-" && line.new !== null ? noteOf.get(line.new) : undefined;
          return (
            <div
              key={index}
              className={styles.row}
              data-sign={line.sign}
              data-line={line.sign !== "-" ? (line.new ?? undefined) : undefined}
              data-faded={(twoSides && line.sign === " ") || undefined}
              data-mark={isMarked(line, marked) || undefined}
            >
              {hasNotes && (
                <span className={styles.dotCell}>
                  {note !== undefined && <NoteDot note={note} />}
                </span>
              )}
              {twoSides && <span className={styles.number}>{line.old}</span>}
              <span className={styles.number}>{line.new}</span>
              <span className={styles.sign} aria-hidden="true">
                {line.sign === " " ? "" : line.sign}
              </span>
              <span className={styles.text}>
                <LineText line={line} oldTokens={oldTokens} newTokens={newTokens} />
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function NoteDot({ note }: { note: LineNote }) {
  return (
    <Popover
      delay={HOVER_MS}
      openOnClick
      side="top"
      className={styles.noteTip}
      trigger={(tipId) => (
        <button
          type="button"
          className={styles.dot}
          aria-label={`Explain line ${note.line}`}
          aria-describedby={tipId}
        />
      )}
    >
      <InlineMarkdown text={note.note} />
    </Popover>
  );
}

function isMarked(line: DiffLine, marked: [number, number] | null): boolean {
  if (marked === null || line.sign === "-" || line.new === null) {
    return false;
  }
  return line.new >= marked[0] && line.new <= marked[1];
}

function LineText({
  line,
  oldTokens,
  newTokens,
}: {
  line: DiffLine;
  oldTokens: TokenLines | null;
  newTokens: TokenLines | null;
}) {
  // A "-" row lives only on the old side; every other row is on the new side (or in the one file shown).
  const tokens = line.sign === "-" ? oldTokens : newTokens;
  const number = line.sign === "-" ? line.old : line.new; // 1-based
  const lineTokens = number === null ? undefined : tokens?.[number - 1];
  if (lineTokens === undefined) {
    return line.text;
  }
  return <TokenSpans tokens={lineTokens} />;
}

function sideText(lines: DiffLine[], sign: "-" | "+"): string {
  const kept: string[] = [];
  for (const line of lines) {
    if (line.sign === " " || line.sign === sign) {
      kept.push(line.text);
    }
  }
  return kept.join("\n");
}
