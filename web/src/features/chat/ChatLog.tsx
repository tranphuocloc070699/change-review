// The chat's messages: yours as plain text, the agent's as markdown, and the answer that is still coming.
// Motion (M14): only the turn you just sent moves. Your message slides in, "Thinking…" breathes, the answer pops in
// with its first text. The streamed answer sits at the list place its history copy will take, so when the history
// is refetched at the end React keeps the same element: it shows once and doesn't play twice.
// M34: the answer flows out at a steady pace (pace.ts); the list follows the newest text until you scroll up, and
// "Jump to latest" brings you back (use-stick-to-bottom).
import { ArrowDown } from "lucide-react";
import { useStickToBottom } from "use-stick-to-bottom";
import type { ChatTurn } from "../../api/client";
import { ChatMarkdown } from "./ChatMarkdown";
import styles from "./ChatLog.module.css";
import { usePacedText } from "./pace";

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
  // "instant" at first: back from the terminal the log is new, and it must open at its end, not scroll there.
  const { scrollRef, contentRef, isAtBottom, scrollToBottom } =
    useStickToBottom({ initial: "instant", resize: "smooth" });
  // Once the refetched history holds the turn, it is the only copy shown.
  const streaming =
    live !== null && sentAt !== null && turns.length <= sentAt ? live : null;
  const shown: ChatTurn[] =
    streaming === null
      ? turns
      : [
          ...turns,
          streaming.question,
          {
            role: "agent",
            text: streaming.answer,
            attachments: [],
          },
        ];
  const liveIndex = streaming === null ? null : shown.length - 1;

  return (
    <div
      role="log"
      aria-label="Chat messages"
      className={styles.log}
      ref={scrollRef}
    >
      <div className={styles.content} ref={contentRef}>
        {shown.length === 0 && (
          <p className={styles.empty}>
            Ask about the change. The agent reads the review file and the
            changed files.
          </p>
        )}
        {shown.map((turn, index) =>
          turn.role === "user" ? (
            <div
              key={index}
              className={`${styles.user} ${index === sentAt ? styles.sent : ""}`}
            >
              {turn.text}
              {turn.attachments.length > 0 && (
                <span className={styles.files}>
                  {turn.attachments.map((path) => (
                    <span key={path} className={styles.file} title={path}>
                      {fileName(path)}
                    </span>
                  ))}
                </span>
              )}
            </div>
          ) : (
            <AgentAnswer
              key={index}
              text={turn.text}
              streaming={index === liveIndex}
              arrived={sentAt !== null && index === sentAt + 1}
            />
          ),
        )}
      </div>
      {/* A row of no height that sticks to the log's bottom edge: the button floats there, nothing moves. */}
      <div className={styles.jumpRow}>
        {!isAtBottom && (
          <button
            type="button"
            className={styles.jump}
            onClick={() => void scrollToBottom()}
          >
            <ArrowDown size={16} strokeWidth={1.75} aria-hidden="true" />
            Jump to latest
          </button>
        )}
      </div>
    </div>
  );
}

type AnswerProps = {
  text: string;
  streaming: boolean; // still coming: shown at a steady pace
  arrived: boolean; // the answer to the message you just sent: it pops in
};

function AgentAnswer({ text, streaming, arrived }: AnswerProps) {
  const paced = usePacedText(text, streaming);
  return (
    <div role="article" aria-label="Agent answer" className={styles.agent}>
      {paced === "" ? (
        <span className={styles.thinking}>Thinking…</span>
      ) : (
        <div className={arrived ? styles.arrived : undefined}>
          <ChatMarkdown text={paced} streaming={streaming} />
        </div>
      )}
    </div>
  );
}

// ".change-review/chat/attachments/004/1-shot.png" -> "shot.png": the name you pasted, without the number.
function fileName(path: string): string {
  const last = path.slice(path.lastIndexOf("/") + 1);
  return last.replace(/^\d+-/, "");
}
