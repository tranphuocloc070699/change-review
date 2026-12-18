// `/t` (M13): the agent's own terminal in the chat column. xterm.js draws it; a WebSocket carries the keys to
// a pty on the server and its output back. The colors are read from tokens.css, so the theme switch (M10) repaints it.
// M36: the page can type a command in it (an install); a marker line after it tells the page that it ended, and how.
import { FitAddon } from "@xterm/addon-fit";
import { Terminal, type ITheme } from "@xterm/xterm";
import "@xterm/xterm/css/xterm.css";
import { useEffect, useRef } from "react";
import { useTheme } from "../../state/theme";
import { findEnd, withEndMarker } from "./endMarker";
import { isSwapKey } from "./swapKey";
import styles from "./TerminalView.module.css";

export type Typed = { command: string; id: number }; // M36: a command to type, once per id

type Props = {
  hidden: boolean; // back in the chat: the terminal keeps running, out of sight
  typed: Typed | null; // M36: "brew install go", typed and entered once the socket is open
  onEnded: (code: number) => void; // M36: the typed command ended with this exit code
};

export default function TerminalView({ hidden, typed, onEnded }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const terminal = useRef<Terminal | null>(null);
  const theme = useTheme();
  // M36: the socket, for typing from outside the setup effect; the text waiting for it to open; the last id typed
  // (StrictMode runs effects twice: one id is typed once); and whether a typed command has not ended yet.
  const socketRef = useRef<WebSocket | null>(null);
  const pending = useRef<string | null>(null);
  const typedId = useRef<number | null>(null);
  const waiting = useRef(false);
  const endedRef = useRef(onEnded); // the latest onEnded, for the socket's handler set up once

  useEffect(() => {
    endedRef.current = onEnded;
  }, [onEnded]);

  useEffect(() => {
    const element = box.current;
    if (element === null) {
      return;
    }
    // step 1: the screen
    const term = new Terminal({
      fontFamily: token("--font-mono"),
      fontSize: 12.5,
      cursorBlink: true,
      theme: themeFromTokens(),
    });
    const fit = new FitAddon();
    term.loadAddon(fit);
    // Ctrl+` is ours, not the shell's: xterm skips it, and the key goes on up to ChatPanel's listener (M16).
    term.attachCustomKeyEventHandler((event) => !isSwapKey(event));
    term.open(element);
    terminal.current = term;
    // step 2: the socket (same origin, so the browser sends the token cookie and our Origin)
    const socket = new WebSocket(`ws://${window.location.host}/api/terminal`);
    socket.binaryType = "arraybuffer";
    socketRef.current = socket;
    const decoder = new TextDecoder();
    let seen = ""; // the end of the output so far, where the marker is looked for
    socket.onopen = () => {
      sendSize();
      if (pending.current !== null) {
        socket.send(JSON.stringify({ type: "input", data: pending.current }));
        pending.current = null;
      }
    };
    socket.onmessage = (event: MessageEvent<ArrayBuffer | string>) => {
      if (typeof event.data !== "string") {
        const bytes = new Uint8Array(event.data);
        term.write(bytes);
        if (waiting.current) {
          const end = findEnd(seen + decoder.decode(bytes, { stream: true }));
          seen = end.rest;
          if (end.code !== null) {
            waiting.current = false;
            endedRef.current(end.code);
          }
        }
        return;
      }
      const message: unknown = JSON.parse(event.data);
      term.write(`\r\n${endText(message)}\r\n`);
    };
    const typing = term.onData((data) => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: "input", data }));
      }
    });
    // step 3: follow the column's size
    function sendSize(): void {
      if (element === null || element.clientWidth === 0) {
        return; // hidden: keep the last size
      }
      fit.fit();
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(
          JSON.stringify({ type: "resize", rows: term.rows, cols: term.cols }),
        );
      }
    }
    const watcher = new ResizeObserver(sendSize);
    watcher.observe(element);
    // Cleanup undoes all three: the server stops the command when the socket closes.
    return () => {
      watcher.disconnect();
      typing.dispose();
      socket.close();
      socketRef.current = null;
      term.dispose();
      terminal.current = null;
    };
  }, []);

  // M36: type the command and Enter, now or as soon as the socket opens.
  useEffect(() => {
    if (typed === null || typed.id === typedId.current) {
      return;
    }
    typedId.current = typed.id;
    waiting.current = true;
    const text = `${withEndMarker(typed.command)}\r`;
    const socket = socketRef.current;
    if (socket !== null && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "input", data: text }));
    } else {
      pending.current = text;
    }
  }, [typed]);

  useEffect(() => {
    if (terminal.current !== null) {
      terminal.current.options.theme = themeFromTokens();
    }
  }, [theme]);

  useEffect(() => {
    if (!hidden) {
      terminal.current?.focus();
    }
  }, [hidden]);

  return (
    <section aria-label="Terminal" className={styles.terminal} hidden={hidden}>
      <div ref={box} className={styles.screen} />
    </section>
  );
}

// {"type": "exit", "code": 0} -> "[ended with exit code 0]"; {"type": "error", "message": "claude not found..."}.
function endText(message: unknown): string {
  if (typeof message !== "object" || message === null) {
    return "";
  }
  if ("type" in message && message.type === "exit" && "code" in message) {
    return `[ended with exit code ${String(message.code)}]`;
  }
  if ("message" in message && typeof message.message === "string") {
    return message.message;
  }
  return "";
}

function themeFromTokens(): ITheme {
  return {
    background: token("--canvas"),
    foreground: token("--ink"),
    cursor: token("--accent"),
    cursorAccent: token("--canvas"),
    selectionBackground: token("--accent-bg"),
  };
}

// "--ink" -> "#1d1d1f": xterm draws its own colors, so it needs the values, not var(...).
function token(name: string): string {
  return getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim();
}
