// The terminal-like input: a ">" prompt, Enter sends, Shift+Enter makes a new line, "/" opens the command menu.
import { MessageSquare, SendHorizontal, X } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import styles from "./ChatInput.module.css";
import { commandOf, SlashMenu, type Command } from "./SlashMenu";

type Props = {
  stepId: string | null; // the chip: "Ask about this step" put it here
  busy: boolean; // an answer is streaming
  onClearStep: () => void;
  onSend: (message: string) => void;
  onCommand: (command: Command) => void; // /clear, /terminal, /chat: never sent to the agent
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

export function ChatInput({
  stepId,
  busy,
  onClearStep,
  onSend,
  onCommand,
}: Props) {
  const [text, setText] = useState("");
  const slash = text.startsWith("/") && !text.includes(" ");

  function send(): void {
    const message = text.trim();
    if (message === "" || busy) {
      return;
    }
    const command = commandOf(message); // "/terminal" typed in full, then Enter
    if (command !== null) {
      runCommand(command);
      return;
    }
    onSend(message);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  }

  function runCommand(command: Command): void {
    setText("");
    onCommand(command);
  }

  return (
    <div className={styles.box}>
      {slash && <SlashMenu filter={text} onPick={runCommand} />}
      {stepId !== null && (
        <span className={styles.chip}>
          <MessageSquare {...ICON} />
          {stepId}
          <button
            type="button"
            className={styles.unchip}
            aria-label={`Stop asking about ${stepId}`}
            onClick={onClearStep}
          >
            <X size={14} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </span>
      )}
      <div className={styles.row}>
        <span className={styles.prompt} aria-hidden="true">
          &gt;
        </span>
        <textarea
          aria-label="Message"
          className={styles.text}
          rows={2}
          value={text}
          placeholder="Ask about this change, or / for commands"
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <button
          type="button"
          className={styles.send}
          aria-label="Send"
          disabled={busy || text.trim() === ""}
          onClick={send}
        >
          <SendHorizontal {...ICON} />
        </button>
      </div>
    </div>
  );
}
