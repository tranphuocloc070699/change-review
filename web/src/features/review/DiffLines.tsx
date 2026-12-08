// One file's rows in the file view (M12): line numbers, the sign, and the code with syntax colors (M11). In a diff
// the project's side and the AI's side are colored apart (a string opened on one side stays open only there), and
// unchanged lines are faded so the changes stand out.
import type { DiffLine } from "../../api/client";
import { TokenSpans } from "../../ui/Code";
import { languageOf, useTokens, type TokenLines } from "../../ui/highlight";
import styles from "./DiffLines.module.css";

type Props = {
  path: string; // "src/app/maven.py": picks the language
  lines: DiffLine[];
  isDiff: boolean; // a changed file: show the old line numbers and fade unchanged lines
};

export function DiffLines({ path, lines, isDiff }: Props) {
  const language = languageOf(path);
  // The two whole texts, rebuilt from the rows: " " and "-" rows are the project's file, " " and "+" the AI's copy.
  const oldTokens = useTokens(sideText(lines, "-"), language);
  const newTokens = useTokens(sideText(lines, "+"), language);

  return (
    <div className={styles.box}>
      {lines.map((line, index) => (
        <div
          key={index}
          className={styles.line}
          data-sign={line.sign}
          data-faded={(isDiff && line.sign === " ") || undefined}
        >
          {isDiff && <span className={styles.number}>{line.old}</span>}
          <span className={styles.number}>{line.new}</span>
          <span className={styles.sign} aria-hidden="true">
            {line.sign === " " ? "" : line.sign}
          </span>
          <span className={styles.text}>
            <LineText line={line} oldTokens={oldTokens} newTokens={newTokens} />
          </span>
        </div>
      ))}
    </div>
  );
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
  // A "-" row lives only in the project's file; every other row is in the AI's copy (or in the one file shown).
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
