// The one key that swaps the chat column between the chat and the terminal (M16). ChatPanel acts on it; TerminalView
// keeps it from the shell.

// Ctrl+` (VS Code's terminal key). Not Cmd+`: macOS takes it to switch windows, so the page never sees it.
export function isSwapKey(event: KeyboardEvent): boolean {
  return event.ctrlKey && !event.metaKey && event.code === "Backquote";
}
