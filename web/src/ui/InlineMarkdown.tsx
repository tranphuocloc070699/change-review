// A short text with `code` and **bold** only (M18: questions, verdicts, line notes). Built from React elements, never
// HTML from data (CONVENTIONS). Anything else stays plain text.
import { Fragment } from "react";
import styles from "./InlineMarkdown.module.css";

const PIECE = /(`[^`]+`|\*\*[^*]+\*\*)/; // "`ATest.java`" or "**.stem**"

export function InlineMarkdown({ text }: { text: string }) {
  const pieces = text.split(PIECE);
  return (
    <>
      {pieces.map((piece, index) => {
        if (piece.startsWith("`") && piece.endsWith("`") && piece.length > 2) {
          return (
            <code key={index} className={styles.code}>
              {piece.slice(1, -1)}
            </code>
          );
        }
        if (piece.startsWith("**") && piece.endsWith("**") && piece.length > 4) {
          return (
            <strong key={index} className={styles.strong}>
              {stripCode(piece.slice(2, -2))}
            </strong>
          );
        }
        return <Fragment key={index}>{piece}</Fragment>;
      })}
    </>
  );
}

// "**class X:**" is bold code-ish text; it is shown in the mono font, without the backticks inside.
function stripCode(text: string): string {
  return text.replaceAll("`", "");
}
