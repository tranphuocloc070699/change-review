// The terminal-like input: a ">" prompt, Enter sends, Shift+Enter makes a new line, "/" opens the command menu.
// M16: it grows with the text (3 lines, up to 40% of the chat column), and takes files pasted or dropped on it.
import { Paperclip, SendHorizontal, X } from "lucide-react";
import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ClipboardEvent,
  type DragEvent,
  type KeyboardEvent,
} from "react";
import { postAttachment, type ChatAttachment } from "../../api/client";
import styles from "./ChatInput.module.css";
import { commandOf, SlashMenu, type Command } from "./SlashMenu";

type Props = {
  busy: boolean; // an answer is streaming
  focusOnMount: boolean; // back from the terminal: the keys come here again
  onSend: (message: string, attachments: ChatAttachment[]) => void;
  onCommand: (command: Command) => void; // /clear, /t, /chat: never sent to the agent
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;
const MAX_SHARE = 0.4; // of the chat column's height; past it the text scrolls

export function ChatInput({ busy, focusOnMount, onSend, onCommand }: Props) {
  const [text, setText] = useState("");
  const [files, setFiles] = useState<ChatAttachment[]>([]);
  const [uploading, setUploading] = useState(0); // files still on their way to the server
  const [uploadError, setUploadError] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const slash = text.startsWith("/") && !text.includes(" ");

  // Grow with the text: measure the content, then cap it. Before paint, so it never jumps.
  useLayoutEffect(() => {
    const element = box.current;
    if (element === null) {
      return;
    }
    element.style.height = "auto"; // the 3 rows, so scrollHeight is the text's own height
    const column = element.closest("aside")?.clientHeight ?? window.innerHeight;
    element.style.height = `${Math.min(element.scrollHeight, column * MAX_SHARE)}px`;
  }, [text]);

  useEffect(() => {
    if (focusOnMount) {
      box.current?.focus();
    }
  }, [focusOnMount]);

  function send(): void {
    const message = text.trim();
    if (message === "" || busy || uploading > 0) {
      return;
    }
    const command = commandOf(message); // "/t" typed in full, then Enter
    if (command !== null) {
      runCommand(command);
      return;
    }
    onSend(message, files);
    setText("");
    setFiles([]);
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

  // Text pastes as text; only a paste that carries files (a screenshot, files copied in Finder) is taken here.
  function onPaste(event: ClipboardEvent<HTMLTextAreaElement>): void {
    const pasted = Array.from(event.clipboardData.files);
    if (pasted.length === 0) {
      return;
    }
    event.preventDefault();
    void upload(pasted);
  }

  function onDrop(event: DragEvent<HTMLDivElement>): void {
    const dropped = Array.from(event.dataTransfer.files);
    if (dropped.length === 0) {
      return;
    }
    event.preventDefault();
    void upload(dropped);
  }

  async function upload(picked: File[]): Promise<void> {
    setUploadError(null);
    setUploading((count) => count + picked.length);
    for (const file of picked) {
      try {
        const saved = await postAttachment(file);
        setFiles((now) => [...now, saved]);
      } catch (refused) {
        setUploadError(
          refused instanceof Error ? refused.message : String(refused),
        );
      } finally {
        setUploading((count) => count - 1);
      }
    }
  }

  function remove(path: string): void {
    setFiles((now) => now.filter((file) => file.path !== path));
  }

  return (
    <div
      className={styles.box}
      onDragOver={(event) => event.preventDefault()}
      onDrop={onDrop}
    >
      {slash && <SlashMenu filter={text} onPick={runCommand} />}
      {files.length > 0 && (
        <div className={styles.chips}>
          {files.map((file) => (
            <span key={file.path} className={styles.chip}>
              <Paperclip {...ICON} />
              {file.name}
              <button
                type="button"
                className={styles.unchip}
                aria-label={`Remove ${file.name}`}
                onClick={() => remove(file.path)}
              >
                <X size={14} strokeWidth={1.75} aria-hidden="true" />
              </button>
            </span>
          ))}
        </div>
      )}
      {uploadError !== null && (
        <div role="alert" className={styles.uploadError}>
          {uploadError}
        </div>
      )}
      <div className={styles.row}>
        <span className={styles.prompt} aria-hidden="true">
          &gt;
        </span>
        <textarea
          ref={box}
          aria-label="Message"
          className={styles.text}
          rows={3}
          value={text}
          placeholder="Ask about this change, / for commands, paste or drop files"
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
          onPaste={onPaste}
        />
        <button
          type="button"
          className={styles.send}
          aria-label="Send"
          disabled={busy || uploading > 0 || text.trim() === ""}
          onClick={send}
        >
          <SendHorizontal {...ICON} />
        </button>
      </div>
    </div>
  );
}
