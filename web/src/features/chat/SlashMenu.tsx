// The "/" command menu above the chat input: /clear, and /t (your shell) and /chat to switch the column (M13, M16).
import { Eraser, MessageSquare, SquareTerminal } from "lucide-react";
import type { ReactNode } from "react";
import styles from "./SlashMenu.module.css";

export type Command = "/clear" | "/t" | "/chat";

type Props = {
  filter: string; // what you typed: "/", "/te"
  onPick: (command: Command) => void;
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

export const COMMANDS: { name: Command; help: string; icon: ReactNode }[] = [
  {
    name: "/clear",
    help: "Forget this change's chat",
    icon: <Eraser {...ICON} />,
  },
  {
    name: "/t",
    help: "A terminal in the project folder (Ctrl+`)",
    icon: <SquareTerminal {...ICON} />,
  },
  {
    name: "/chat",
    help: "Back to the chat (Ctrl+`)",
    icon: <MessageSquare {...ICON} />,
  },
];

/** "/t" -> "/t"; "hello" or "/nope" -> null. */
export function commandOf(text: string): Command | null {
  for (const command of COMMANDS) {
    if (command.name === text) {
      return command.name;
    }
  }
  return null;
}

export function SlashMenu({ filter, onPick }: Props) {
  const shown = COMMANDS.filter((command) => command.name.startsWith(filter));
  if (shown.length === 0) {
    return null;
  }
  return (
    <div role="menu" aria-label="Commands" className={styles.menu}>
      {shown.map((command) => (
        <button
          key={command.name}
          type="button"
          role="menuitem"
          aria-label={command.name}
          className={styles.item}
          onClick={() => onPick(command.name)}
        >
          {command.icon}
          <span className={styles.name}>{command.name}</span>
          <span className={styles.help}>{command.help}</span>
        </button>
      ))}
    </div>
  );
}
