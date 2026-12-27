// The questions of one feature at a time (M31): "Part 1 of 2 · Tray menu opens Settings", how many you answered,
// Previous / Next part, the part's cards, then what you learned. When the part is done, `What this feature does`
// lists its takeaways in order; when every part is done, `What this change does` lists them all, part by part.
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import type { QuestionView } from "../../api/client";
import { Button } from "../../ui/Button";
import type { Part } from "./parts";
import styles from "./QuestionParts.module.css";
import { Takeaways } from "./Takeaways";

type Props = {
  parts: Part<QuestionView>[];
  index: number; // 0: the first part is shown
  onIndex: (index: number) => void;
  card: (question: QuestionView) => ReactNode; // a QuestionCard, made in QuestionsTab
};

export function QuestionParts({ parts, index, onIndex, card }: Props) {
  const part = parts[index];
  if (part === undefined) {
    return null;
  }
  const answered = part.questions.filter((question) => question.last !== null);
  const partDone = answered.length === part.questions.length;
  const allDone = parts.every((one) =>
    one.questions.every((question) => question.last !== null),
  );

  return (
    <>
      <header className={styles.header}>
        <h3 className={styles.title}>
          Part {index + 1} of {parts.length} · {part.feature}
        </h3>
        <div className={styles.row}>
          <span className={styles.count}>
            {answered.length} of {part.questions.length} answered
          </span>
          {parts.length > 1 && (
            <span className={styles.nav}>
              <Button
                look="ghost"
                icon={
                  <ChevronLeft
                    size={16}
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                }
                disabled={index === 0}
                onClick={() => onIndex(index - 1)}
              >
                Previous part
              </Button>
              <Button
                look="ghost"
                icon={
                  <ChevronRight
                    size={16}
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                }
                disabled={index === parts.length - 1}
                onClick={() => onIndex(index + 1)}
              >
                Next part
              </Button>
            </span>
          )}
        </div>
      </header>
      {part.questions.map(card)}
      {partDone && (
        <Takeaways
          label="What this feature does"
          groups={[{ feature: null, questions: part.questions }]}
        />
      )}
      {allDone && parts.length > 1 && (
        <Takeaways label="What this change does" groups={parts} />
      )}
    </>
  );
}
