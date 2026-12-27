// One question of the Questions tab (M18; on the Diagram tab until M38): the question, then choices to pick (radio buttons or checkboxes) or a
// workflow's steps to put in order, then Check. Under the question, a link that opens the lines beside the questions.
// Checking again replaces the last answer.
// The verdict sits in the choices (round 7, ~/.agents/practices/ui.md "Quiz Answers"): after Check each picked choice
// turns green when it is a right one and red when not, and a right one you didn't pick gets a green dashed edge. With
// one pick, its Why (and the Answer, when wrong) grows open inside it. "Pick many" and a workflow get one Why under the
// list (a workflow's list also gets the green / red edge). Picking or moving again hides the verdict until the next Check.
// M31: the link reads "Show the code · maven.py:11-14" (read the question, look at the code, come back and answer), and
// after a Check the takeaway ("So: …") shows under the answer, so you keep what the question taught.
import { FileCode, Send } from "lucide-react";
import { useState } from "react";
import type { AnswerView, QuestionView } from "../../api/client";
import { useCheckAnswer } from "../../api/queries";
import { Button } from "../../ui/Button";
import { Grow } from "../../ui/Grow";
import { InlineMarkdown } from "../../ui/InlineMarkdown";
import styles from "./QuestionCard.module.css";
import { WorkflowSteps } from "./WorkflowSteps";

type Props = {
  question: QuestionView;
  onOpenLines: (path: string, lines: [number, number]) => void;
};

export type Verdict = "right" | "wrong";
type ChoiceMark = Verdict | "missed";

// One choice after a Check: picked and right -> green, picked and not right -> red, right but not picked -> "missed".
function markOf(last: AnswerView, place: number): ChoiceMark | undefined {
  const isRight = last.correct.includes(place);
  if (last.picked.includes(place)) {
    return isRight ? "right" : "wrong";
  }
  return isRight ? "missed" : undefined;
}

export function QuestionCard({ question, onOpenLines }: Props) {
  const isWorkflow = question.workflow.length > 0;
  const [picked, setPicked] = useState<number[]>(question.last?.picked ?? []);
  const [order, setOrder] = useState<number[]>(() => firstOrder(question));
  // true after a pick or a move that came after the last Check: the verdict no longer fits what you see
  const [changed, setChanged] = useState(false);
  const check = useCheckAnswer(question.n);
  const last = question.last;
  const ready = isWorkflow || picked.length > 0; // a workflow always has an order: the shown one at first
  const shown = last !== null && !changed && !check.isPending;
  const verdict: Verdict | undefined = shown
    ? last.right
      ? "right"
      : "wrong"
    : undefined;
  // The Why lives in the first choice of the last checked answer; it stays there, shut, when you pick again, so it
  // can slide shut.
  const whyPlace = last === null ? null : Math.min(...last.picked);
  // The Why explains the whole answer, so with several picks (or a workflow) it goes once under the list.
  const whyBelow = isWorkflow || question.pick === "many";

  function toggle(place: number): void {
    setChanged(true);
    if (question.pick === "one") {
      setPicked([place]);
      return;
    }
    setPicked(
      picked.includes(place)
        ? picked.filter((one) => one !== place)
        : [...picked, place],
    );
  }

  function reorder(next: number[]): void {
    setChanged(true);
    setOrder(next);
  }

  const first = question.lines[0] ?? 1; // [11, 14]
  const end = question.lines[1] ?? first;
  const fileName = question.file.split("/").pop() ?? question.file;

  return (
    <article
      id={`question-${question.n}`}
      tabIndex={-1} // "Back to question 2" puts the focus here (M31)
      aria-label={`Question ${question.n}`}
      className={styles.card}
    >
      <p className={styles.question}>
        <InlineMarkdown text={question.question} />
      </p>
      {/* Where the answer is, before you answer: opens the file with these lines marked. */}
      <a
        href={`#${question.file}:${first}`}
        className={styles.link}
        onClick={(event) => {
          event.preventDefault();
          onOpenLines(question.file, [first, end]);
        }}
      >
        <FileCode size={16} strokeWidth={1.75} aria-hidden="true" />
        Show the code ·{" "}
        <span className={styles.where}>
          {fileName}:{first === end ? first : `${first}-${end}`}
        </span>
      </a>
      {isWorkflow ? (
        <>
          <WorkflowSteps
            steps={question.workflow}
            order={order}
            onOrder={reorder}
            verdict={verdict}
          />
        </>
      ) : (
        <fieldset aria-label="Choices" className={styles.choices}>
          {question.pick === "many" && (
            <legend className={styles.hint}>Pick all that are true</legend>
          )}
          {question.choices.map((choice, place) => (
            // The box is a div around the label, so the Why inside it is not part of the choice's name.
            <div
              key={place}
              className={styles.choice}
              data-verdict={shown ? markOf(last, place) : undefined}
            >
              <label className={styles.pick}>
                <input
                  type={question.pick === "one" ? "radio" : "checkbox"}
                  name={`question-${question.n}`}
                  checked={picked.includes(place)}
                  onChange={() => toggle(place)}
                />
                <span>
                  <InlineMarkdown text={choice} />
                </span>
              </label>
              {/* One pick: every choice keeps a shut Grow, so the one that opens is already in the page and slides
                  open (one mounted already open would just appear: the first Check, or a Why that moves). */}
              {!whyBelow && (
                <Grow
                  open={shown && place === whyPlace}
                  className={styles.whyInside}
                >
                  {last !== null && place === whyPlace && <Facts last={last} />}
                </Grow>
              )}
            </div>
          ))}
        </fieldset>
      )}
      {/* A workflow or "pick many": one Why for the whole answer, under the list. Always in the page, so it slides. */}
      {whyBelow && (
        <Grow open={shown} className={styles.whyUnder}>
          {last !== null && <Facts last={last} />}
        </Grow>
      )}
      <Grow open={shown && Boolean(last?.takeaway)}>
        {last?.takeaway && (
          <p className={styles.takeaway}>
            <InlineMarkdown text={last.takeaway} />
          </p>
        )}
      </Grow>
      <div className={styles.actions}>
        <Button
          look="soft"
          icon={<Send size={16} strokeWidth={1.75} />}
          disabled={!ready || check.isPending}
          onClick={() => {
            setChanged(false);
            check.mutate(
              isWorkflow ? { picked: [], order } : { picked, order: [] },
            );
          }}
        >
          {check.isPending ? "Checking…" : "Check"}
        </Button>
      </div>
      {/* Color is not the only sign: a screen reader hears this. */}
      <div role="status" className={styles.hidden}>
        {verdict === "right" && "Right"}
        {verdict === "wrong" && "Not right"}
      </div>
      {check.isError && (
        <div role="alert" className={styles.error}>
          {check.error.message}
        </div>
      )}
    </article>
  );
}

// Why, and the right Answer when yours was wrong. A right answer may be a guess, so it gets the reason too.
function Facts({ last }: { last: AnswerView }) {
  return (
    <dl className={styles.facts}>
      <Fact term="Why" text={last.why} />
      {last.answer !== null && <Fact term="Answer" text={last.answer} />}
    </dl>
  );
}

// The order you checked last, or the shown order (0, 1, 2 …) when there is none or the steps changed since.
function firstOrder(question: QuestionView): number[] {
  const shown = question.workflow.map((_, place) => place);
  const saved = question.last?.order ?? [];
  return saved.length === shown.length ? saved : shown;
}

function Fact({ term, text }: { term: string; text: string }) {
  return (
    <>
      <dt>{term}</dt>
      <dd>
        <InlineMarkdown text={text} />
      </dd>
    </>
  );
}
