// Which side panels are hidden (M30): Project files on the left, the chat on the right. Kept in this browser, like the
// theme: it is how you like to read, not part of the review. App owns the state; this file holds the pure rules.

export type Hidden = { files: boolean; chat: boolean };
export type Panel = "files" | "chat" | "both";

const KEY = "change-review.panels";
const NONE: Hidden = { files: false, chat: false };

// `[` the files panel, `]` the chat, `\` both. Not ⌥⌘B / ⌘⇧B: Chrome on a Mac keeps those for bookmarks.
export const PANEL_KEYS: Record<string, Panel> = { "[": "files", "]": "chat", "\\": "both" };

type KeyPress = {
  key: string; // "["
  ctrlKey: boolean;
  metaKey: boolean;
  altKey: boolean;
  isComposing: boolean;
};
type Focus = { tagName: string; isContentEditable: boolean } | null; // document.activeElement

/** The panel a key press toggles, or null: other keys, a key with ⌘ / Ctrl / ⌥, or while you type in a box. */
export function panelForKey(press: KeyPress, focus: Focus): Panel | null {
  if (press.ctrlKey || press.metaKey || press.altKey || press.isComposing) {
    return null;
  }
  if (isTyping(focus)) {
    return null;
  }
  return PANEL_KEYS[press.key] ?? null;
}

/** A text box, the chat input or the terminal (xterm takes keys through a textarea) has the focus. */
export function isTyping(focus: Focus): boolean {
  if (focus === null) {
    return false;
  }
  const tag = focus.tagName; // "TEXTAREA"
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || focus.isContentEditable;
}

/** Hide or show one panel; "both" hides both, or shows both when both are already hidden (the header button). */
export function toggle(hidden: Hidden, panel: Panel): Hidden {
  if (panel === "files") {
    return { ...hidden, files: !hidden.files };
  }
  if (panel === "chat") {
    return { ...hidden, chat: !hidden.chat };
  }
  const bothHidden = hidden.files && hidden.chat;
  return { files: !bothHidden, chat: !bothHidden };
}

/** What was saved ('{"files":true,"chat":false}'), or both shown when nothing or something unknown was saved. */
export function hiddenFrom(saved: string | null): Hidden {
  if (saved === null) {
    return NONE;
  }
  try {
    const parsed: unknown = JSON.parse(saved);
    if (typeof parsed !== "object" || parsed === null) {
      return NONE;
    }
    const files = "files" in parsed && parsed.files === true;
    const chat = "chat" in parsed && parsed.chat === true;
    return { files, chat };
  } catch {
    return NONE; // not JSON: someone edited it by hand
  }
}

export function readHidden(): Hidden {
  return hiddenFrom(localStorage.getItem(KEY));
}

export function saveHidden(hidden: Hidden): void {
  localStorage.setItem(KEY, JSON.stringify(hidden));
}
