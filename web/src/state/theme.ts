// Light or dark (M10). The choice ("system", "light", "dark") is kept in this browser, not in the project: it is how
// you like to read, not part of the review. Dark until you pick (M17). "system" follows macOS live. tokens.css reads <html data-theme>.
// A switch cross-fades the whole page (a View Transition, M14); the first paint and reduced motion don't.
import { useSyncExternalStore } from "react";

export type ThemeChoice = "system" | "light" | "dark";
export type Theme = "light" | "dark";

export const THEME_CHOICES: ThemeChoice[] = ["system", "light", "dark"];

const KEY = "change-review.theme";
const DARK_QUERY = "(prefers-color-scheme: dark)";
const STILL_QUERY = "(prefers-reduced-motion: reduce)";
const listeners = new Set<() => void>();

export function resolveTheme(choice: ThemeChoice, prefersDark: boolean): Theme {
  if (choice === "system") {
    return prefersDark ? "dark" : "light";
  }
  return choice;
}

/** A theme switch cross-fades only when the browser can, and the person did not ask for less motion. */
export function crossFades(reducedMotion: boolean, browserCan: boolean): boolean {
  return browserCan && !reducedMotion;
}

/** The saved choice ("light"), or dark when there is none yet or it is not one we know. */
export function choiceFrom(saved: string | null): ThemeChoice {
  for (const choice of THEME_CHOICES) {
    if (choice === saved) {
      return choice;
    }
  }
  return "dark";
}

export function readChoice(): ThemeChoice {
  return choiceFrom(localStorage.getItem(KEY)); // "dark", or null before the first pick
}

/** Set <html data-theme> now, and again whenever the system theme changes. main.tsx calls it once, before render. */
export function followTheme(): void {
  applyTheme();
  window.matchMedia(DARK_QUERY).addEventListener("change", () => {
    switchTheme();
  });
}

/** The ⋮ menu's Theme items: save the choice and repaint. */
export function pickTheme(choice: ThemeChoice): void {
  localStorage.setItem(KEY, choice);
  switchTheme();
}

/** The choice, kept up to date: the menu shows which one is checked. */
export function useThemeChoice(): ThemeChoice {
  return useSyncExternalStore(subscribe, readChoice);
}

/** The theme in use ("dark"), kept up to date: the terminal (M13) repaints with it. */
export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, currentTheme);
}

function currentTheme(): Theme {
  return resolveTheme(readChoice(), window.matchMedia(DARK_QUERY).matches);
}

function applyTheme(): void {
  document.documentElement.dataset.theme = currentTheme();
}

// The browser snapshots the page, applies the theme, and cross-fades the two (motion.css sets 300 ms).
function switchTheme(): void {
  function apply(): void {
    applyTheme();
    notify();
  }
  if (!crossFades(window.matchMedia(STILL_QUERY).matches, "startViewTransition" in document)) {
    apply();
    return;
  }
  document.startViewTransition(apply);
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function notify(): void {
  for (const listener of listeners) {
    listener();
  }
}
