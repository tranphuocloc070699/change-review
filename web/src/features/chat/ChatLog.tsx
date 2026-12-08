// The chat's messages: yours as plain text, the agent's as markdown, and the answer that is still coming.
// Motion (M14): only the turn you just sent moves. Your message slides in, "Thinking…" breathes, the answer pops in
// with its first text. The streamed answer sits at the list place its history copy will take, so when the history
// is refetched at the end React keeps the same element: it shows once and doesn't play twice.
import { useEffect, useRef } from "react";
import type { ChatTurn } from "../../api/client";
import { ChatMarkdown } from "./ChatMarkdown";
import styles from "./ChatLog.module.css";

export type LiveTurn = {
  question: ChatTurn;
  answer: string; // the text streamed so far
};

type Props = {
  turns: ChatTurn[];
  live: LiveTurn | null; // the question being answered now
  sentAt: number | null; // where your last message went in the list (4: after four turns); stays after the answer
};

export function ChatLog({ turns, live, sentAt }: Props) {
  const end = useRef<HTMLDivElement>(null);
  // Once the refetched history holds the turn, it is the only copy shown.
  const streaming =
    live !== null && sentAt !== null && turns.length <= sentAt ? live : null;
  const shown: ChatTurn[] =
    streaming === null
      ? turns
      : [
          ...turns,
          streaming.question,
          { role: "agent", text: streaming.answer, step_id: null },
        ];

  // Keep the newest text in view while it streams in.
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [turns.length, streaming?.answer]);

  return (
    <div role="log" aria-label="Chat messages" className={styles.log}>
      {shown.length === 0 && (
        <p className={styles.empty}>
          Ask about the change. The agent reads the note, the review and the
          step files.
        </p>
      )}
      {shown.map((turn, index) =>
        turn.role === "user" ? (
          <div
            key={index}
            className={`${styles.user} ${index === sentAt ? styles.sent : ""}`}
          >
            {turn.step_id !== null && turn.step_id !== undefined && (
              <span className={styles.chip}>{turn.step_id}</span>
            )}
            {turn.text}
          </div>
        ) : (
          <div key={index} className={styles.agent}>
            {turn.text === "" ? (
              <span className={styles.thinking}>Thinking…</span>
            ) : (
              <div
                className={
                  sentAt !== null && index === sentAt + 1
                    ? styles.arrived
                    : undefined
                }
              >
                <ChatMarkdown text={turn.text} />
              </div>
            )}
          </div>
        ),
      )}
      <div ref={end} />
    </div>
  );
}
