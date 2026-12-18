// The Diagram tab (M18): the map of the change's files on the left, the questions on the right: one feature's part at
// a time when the review file names features (M31), else the picked file's questions.
// A question's "Show the code" swaps the map for the code, its lines marked, so you read it beside the question: the
// columns slide to their new widths and the code fades in. "Back to question 2" shuts the code and puts you back on
// that question, your picks still there (M31). The questions scroll on their own; the map or code stays still.
// Loaded with React.lazy (App.tsx), so the first page load doesn't pay for this tab.
import { ArrowLeft } from "lucide-react";
import { type ReactNode, useState } from "react";
import type { QuestionView } from "../../api/client";
import { useFileMap, useQuestions } from "../../api/queries";
import { Button } from "../../ui/Button";
import styles from "./DiagramTab.module.css";
import { FileMap } from "./FileMap";
import { QuestionCard } from "./QuestionCard";
import { QuestionParts } from "./QuestionParts";
import { partOfFile, partsOf } from "./parts";

// {n: 2, path: "src/app/maven.py", lines: [7, 8]}: the code question 2 opened
type Lines = { n: number; path: string; lines: [number, number] };

type Props = {
  codeView: (path: string, lines: [number, number]) => ReactNode; // the file view, made in App.tsx
};

export function DiagramTab({ codeView }: Props) {
  const map = useFileMap();
  const questions = useQuestions();
  const [choice, setChoice] = useState<string | null>(null);
  const [code, setCode] = useState<Lines | null>(null); // null: the map shows
  const [part, setPart] = useState(0); // the part shown (M31), from 0

  if (map.isError || questions.isError) {
    return (
      <div role="alert" className={styles.empty}>
        {(map.error ?? questions.error)?.message}
      </div>
    );
  }
  if (map.data === undefined || questions.data === undefined) {
    return <p className={styles.empty}>Loading the map…</p>;
  }
  const paths = map.data.files.map((file) => file.path);
  // Picked at first: the file with the most questions (a tie: the first in map order).
  const picked =
    choice !== null && paths.includes(choice)
      ? choice
      : mostAsked(paths, questions.data);
  const own = questions.data.filter((question) => question.file === picked);
  const parts = partsOf(questions.data); // null: no features, the questions go by file
  const shownPart = parts === null ? 0 : Math.min(part, parts.length - 1);

  // A file picked on the map: with parts, go to the first part that asks about it.
  function pickFile(path: string): void {
    setChoice(path);
    const found = parts === null ? -1 : partOfFile(parts, path);
    if (found >= 0) {
      setPart(found);
    }
  }

  // Shut the code and land on the question that opened it: focused and scrolled into view (one column: below the code).
  function backToQuestion(n: number): void {
    setCode(null);
    requestAnimationFrame(() => {
      const card = document.getElementById(`question-${n}`);
      card?.focus({ preventScroll: true });
      card?.scrollIntoView({ block: "nearest" });
    });
  }

  function card(question: QuestionView): ReactNode {
    return (
      <QuestionCard
        key={`${question.n}-${question.question}`}
        question={question}
        onOpenLines={(path, lines) => setCode({ n: question.n, path, lines })}
      />
    );
  }

  return (
    <div className={styles.frame}>
      <div className={styles.tab} data-code={code !== null}>
        {code === null ? (
          <div key="map" className={styles.swap}>
            <FileMap
              map={map.data}
              questions={questions.data}
              picked={picked}
              onPick={pickFile}
            />
          </div>
        ) : (
          <div key="code" className={`${styles.swap} ${styles.code}`}>
            <div className={styles.backs}>
              <Button
                look="ghost"
                icon={
                  <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
                }
                onClick={() => setCode(null)}
              >
                Back to map
              </Button>
              <Button look="ghost" onClick={() => backToQuestion(code.n)}>
                Back to question {code.n}
              </Button>
            </div>
            {codeView(code.path, code.lines)}
          </div>
        )}
        <section aria-label="Questions" className={styles.questions}>
          {questions.data.length === 0 ? (
            <p className={styles.none}>No questions for this change.</p>
          ) : parts !== null ? (
            <QuestionParts
              parts={parts}
              index={shownPart}
              onIndex={setPart}
              card={card}
            />
          ) : (
            <>
              {picked !== null && <h3 className={styles.path}>{picked}</h3>}
              {own.length === 0 && (
                <p className={styles.none}>No questions for this file.</p>
              )}
              {own.map(card)}
            </>
          )}
        </section>
      </div>
    </div>
  );
}

function mostAsked(
  paths: string[],
  questions: { file: string }[],
): string | null {
  let best: string | null = paths[0] ?? null;
  let bestCount = 0;
  for (const path of paths) {
    const count = questions.filter((question) => question.file === path).length;
    if (count > bestCount) {
      best = path;
      bestCount = count;
    }
  }
  return best;
}
