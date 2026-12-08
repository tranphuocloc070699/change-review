// `/terminal` (M13): the agent's own terminal in the chat column. xterm.js draws it; a WebSocket carries the keys to
// a pty on the server and its output back. The colors are read from tokens.css, so the theme switch (M10) repaints it.
import { FitAddon } from "@xterm/addon-fit";
import { Terminal, type ITheme } from "@xterm/xterm";
import "@xterm/xterm/css/xterm.css";
import { useEffect, useRef } from "react";
import { useTheme } from "../../state/theme";
import styles from "./TerminalView.module.css";

type Props = {
  hidden: boolean; // back in the chat: the terminal keeps running, out of sight
};

export function TerminalView({ hidden }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const terminal = useRef<Terminal | null>(null);
  const theme = useTheme();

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
    term.open(element);
    terminal.current = term;
    // step 2: the socket (same origin, so the browser sends the token cookie and our Origin)
    const socket = new WebSocket(`ws://${window.location.host}/api/terminal`);
    socket.binaryType = "arraybuffer";
    socket.onopen = () => {
      sendSize();
    };
    socket.onmessage = (event: MessageEvent<ArrayBuffer | string>) => {
      if (typeof event.data !== "string") {
        term.write(new Uint8Array(event.data));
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
      term.dispose();
      terminal.current = null;
    };
  }, []);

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
    <section
      aria-label="Terminal"
      className={styles.terminal}
      hidden={hidden}
    >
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
