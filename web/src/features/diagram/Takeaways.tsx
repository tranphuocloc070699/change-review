// What you learned (M31): the takeaways of the questions you answered, in order, one list per feature. Inside a
// part it has one list with no name; `What this change does` names each part.
import type { QuestionView } from "../../api/client";
import { InlineMarkdown } from "../../ui/InlineMarkdown";
import styles from "./Takeaways.module.css";

type Group = { feature: string | null; questions: QuestionView[] };

type Props = {
  label: string; // "What this feature does"
  groups: Group[];
};

export function Takeaways({ label, groups }: Props) {
  return (
    <section aria-label={label} className={styles.box}>
      <h4 className={styles.title}>{label}</h4>
      {groups.map((group) => (
        <div key={group.feature ?? ""}>
          {group.feature !== null && (
            <p className={styles.feature}>{group.feature}</p>
          )}
          <ol className={styles.list}>
            {group.questions.map((question) =>
              question.last?.takeaway ? (
                <li key={question.n}>
                  <InlineMarkdown text={question.last.takeaway} />
                </li>
              ) : null,
            )}
          </ol>
        </div>
      ))}
    </section>
  );
}
