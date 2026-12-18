// The chat column on the right: a resizable edge, the title and gear, the messages, and the input. `/t` turns it
// into a terminal (M13); Back to chat hides that again, and it keeps running. Ctrl+` goes back and forth (M16).
// M36: a command from the run panel (an install) opens the terminal and is typed in it.
import { useQueryClient } from "@tanstack/react-query";
import { MessageSquare, Settings2 } from "lucide-react";
import { useEffect, useState } from "react";
import type { ChatAttachment, ChatTurn } from "../../api/client";
import {
  askChat,
  clearChat,
  useChatHistory,
  useChatSettings,
} from "../../api/queries";
import { Button } from "../../ui/Button";
import { ResizeEdge } from "../../ui/ResizeEdge";
import { ChatInput } from "./ChatInput";
import { ChatLog, type LiveTurn } from "./ChatLog";
import styles from "./ChatPanel.module.css";
import { ChatSettings } from "./ChatSettings";
import type { Command } from "./SlashMenu";
import { isSwapKey } from "./swapKey";
import TerminalView, { type Typed } from "./TerminalView";

const WIDTH = { start: 360, min: 200, max: 640 };

type Props = {
  typed: Typed | null; // M36: a command to run in the terminal, from App.tsx
  onTypedEnded: (code: number) => void; // M36: it ended with this exit code
};

export function ChatPanel({ typed, onTypedEnded }: Props) {
  const queryClient = useQueryClient();
  const history = useChatHistory();
  const [width, setWidth] = useState(WIDTH.start);
  const [live, setLive] = useState<LiveTurn | null>(null);
  const [sentAt, setSentAt] = useState<number | null>(null); // where your last message went in the list
  const [error, setError] = useState<string | null>(null);
  const [gearOpen, setGearOpen] = useState(false);
  // "terminal" shows the terminal; once started it stays mounted (hidden in "chat"), so the agent keeps running.
  const [mode, setMode] = useState<"chat" | "terminal">("chat");
  const [terminalStarted, setTerminalStarted] = useState(false);
  // Back from the terminal: the chat slides back in from the left (not on the first load).
  const [cameBack, setCameBack] = useState(false);
  const settings = useChatSettings(gearOpen);

  // Ctrl+` anywhere on the page, the terminal included (TerminalView lets the key through to here).
  useEffect(() => {
    function onKey(event: KeyboardEvent): void {
      if (!isSwapKey(event)) {
        return;
      }
      event.preventDefault();
      if (mode === "chat") {
        openTerminal();
      } else {
        backToChat();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mode]);

  // M36: a command came to run: show the terminal, where it is typed.
  useEffect(() => {
    if (typed !== null) {
      openTerminal();
    }
  }, [typed]);

  async function send(message: string, files: ChatAttachment[]): Promise<void> {
    const paths = files.map((file) => file.path);
    const question: ChatTurn = {
      role: "user",
      text: message,
      attachments: paths,
    };
    setError(null);
    setSentAt(history.data?.length ?? 0);
    setLive({ question, answer: "" });
    try {
      await askChat(queryClient, message, paths, (text) => {
        setLive((now) =>
          now === null ? now : { ...now, answer: now.answer + text },
        );
      });
    } catch (refused) {
      setError(refused instanceof Error ? refused.message : String(refused));
    } finally {
      setLive(null);
    }
  }

  function runCommand(command: Command): void {
    if (command === "/clear") {
      void clear();
    }
    if (command === "/t") {
      openTerminal();
    }
    if (command === "/chat") {
      backToChat();
    }
  }

  function openTerminal(): void {
    setTerminalStarted(true);
    setMode("terminal");
  }

  function backToChat(): void {
    setCameBack(true);
    setMode("chat");
  }

  async function clear(): Promise<void> {
    setError(null);
    try {
      await clearChat(queryClient);
    } catch (refused) {
      setError(refused instanceof Error ? refused.message : String(refused));
    }
  }

  return (
    <aside aria-label="Chat" className={styles.panel} style={{ width }}>
      <ResizeEdge
        label="Resize the chat panel"
        grows="left"
        width={width}
        min={WIDTH.min}
        max={WIDTH.max}
        onWidth={setWidth}
      />
      <div className={styles.column}>
        <div className={styles.top}>
          <h2 className={styles.title}>
            {/* keyed: the new title fades in */}
            <span key={mode} className={styles.titleText}>
              {mode === "chat" ? "Chat" : "Terminal"}
            </span>
          </h2>
          {mode === "terminal" && (
            <Button
              look="ghost"
              className={styles.enter}
              icon={
                <MessageSquare
                  size={16}
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
              }
              aria-label="Back to chat"
              title="Back to chat (Ctrl+`)"
              onClick={backToChat}
            >
              Back to chat
              <kbd className={styles.key}>⌃`</kbd>
            </Button>
          )}
          <button
            type="button"
            className={styles.gear}
            aria-label="Chat settings"
            aria-expanded={gearOpen}
            onClick={() => setGearOpen(!gearOpen)}
          >
            <Settings2 size={16} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
        {gearOpen && settings.data !== undefined && (
          <ChatSettings
            settings={settings.data}
            onClose={() => setGearOpen(false)}
          />
        )}
        {terminalStarted && (
          <TerminalView
            hidden={mode !== "terminal"}
            typed={typed}
            onEnded={onTypedEnded}
          />
        )}
        {mode === "chat" && (
          <div className={cameBack ? styles.back : styles.body}>
            <ChatLog turns={history.data ?? []} live={live} sentAt={sentAt} />
            {error !== null && (
              <div role="alert" className={styles.error}>
                {error}
              </div>
            )}
            <ChatInput
              busy={live !== null}
              focusOnMount={cameBack}
              onSend={(message, files) => void send(message, files)}
              onCommand={runCommand}
            />
          </div>
        )}
      </div>
    </aside>
  );
}
