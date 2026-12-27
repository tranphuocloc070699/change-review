// The Questions tab's questions in parts, one per feature (M31). Pure, so vitest checks it.
// A part keeps the order its feature first comes in; questions with no feature go in a last part "Other" (the same
// rule as `change-review check`). No question has a feature (a review file from before M31): null, the tab shows the
// questions by file as before.

export const OTHER = "Other";

export type Part<Q> = { feature: string; questions: Q[] }; // {feature: "Tray menu opens Settings", questions: [...]}

export function partsOf<Q extends { feature: string | null }>(
  questions: Q[],
): Part<Q>[] | null {
  const named = questions.some((question) => question.feature !== null);
  if (!named) {
    return null;
  }
  const parts: Part<Q>[] = [];
  const other: Q[] = [];
  for (const question of questions) {
    if (question.feature === null) {
      other.push(question);
      continue;
    }
    const part = parts.find((one) => one.feature === question.feature);
    if (part === undefined) {
      parts.push({ feature: question.feature, questions: [question] });
    } else {
      part.questions.push(question);
    }
  }
  if (other.length > 0) {
    parts.push({ feature: OTHER, questions: other });
  }
  return parts;
}

