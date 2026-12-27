// The Questions tab (M38; the right half of the Diagram tab from M18 to M37): one feature's part at a time when the
// review file names features (M31), else every question, under its file's path.
// A question's "Show the code" opens the code on the left, its lines marked, so you read it beside the question: the
// columns slide to their new widths and the code fades in. "Back to question 2" shuts the code and puts you back on
// that question, your picks still there (M31). The questions scroll on their own; the code stays still.
// Loaded with React.lazy (App.tsx), so the first page load doesn't pay for this tab.
import { ArrowLeft } from "lucide-react";
import { type ReactNode, useState } from "react";
import type { QuestionView } from "../../api/client";
import { useQuestions } from "../../api/queries";
import { Button } from "../../ui/Button";
import { QuestionCard } from "./QuestionCard";
import { QuestionParts } from "./QuestionParts";
import styles from "./QuestionsTab.module.css";
import { partsOf } from "./parts";

// {n: 2, path: "src/app/maven.py", lines: [7, 8]}: the code question 2 opened
type Lines = { n: number; path: string; lines: [number, number] };

type Props = {
  codeView: (path: string, lines: [number, number]) => ReactNode; // the file view, made in App.tsx
};

export function QuestionsTab({ codeView }: Props) {
  const questions = useQuestions();
  const [code, setCode] = useState<Lines | null>(null); // null: no code open, the questions get the width
  const [part, setPart] = useState(0); // the part shown (M31), from 0

  if (questions.isError) {
    return (
      <div role="alert" className={styles.empty}>
        {questions.error.message}
      </div>
    );
  }
  if (questions.data === undefined) {
    return <p className={styles.empty}>Loading the questions…</p>;
  }
  const parts = partsOf(questions.data); // null: no features, every question shows
  const shownPart = parts === null ? 0 : Math.min(part, parts.length - 1);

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
          <div />
        ) : (
          <div key="code" className={`${styles.swap} ${styles.code}`}>
            <div className={styles.backs}>
              <Button
                look="ghost"
                icon={
                  <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
                }
                onClick={() => backToQuestion(code.n)}
              >
                Back to question {code.n}
              </Button>
              <Button look="ghost" onClick={() => setCode(null)}>
                Close the code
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
            questions.data.map((question, index) => (
              <div key={`${question.n}-${question.question}`}>
                {/* the file's path above its first question, and again when the next question is on another file */}
                {question.file !== questions.data[index - 1]?.file && (
                  <h3 className={styles.path}>{question.file}</h3>
                )}
                {card(question)}
              </div>
            ))
          )}
        </section>
      </div>
    </div>
  );
}
