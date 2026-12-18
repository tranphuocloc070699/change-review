// A small box of text that opens next to its trigger (role="tooltip"): on hover (after `delay`), on keyboard focus,
// and with `openOnClick` on a click, which keeps it open after the mouse leaves. Escape hides it until the next hover,
// focus or click; a click outside drops the click's hold. The trigger points to it with aria-describedby.
// Used by Badge (M15: what a badge means), DiffLines (round 6: a line's note behind its dot, opens above it, round 7)
// and FilesPanel (round 7: what + and ~ mean).
import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import styles from "./Popover.module.css";

type Props = {
  trigger: (tipId: string) => ReactNode; // the focusable thing; it sets aria-describedby={tipId}
  children: ReactNode; // what the popover says
  delay?: number; // ms the mouse must stay before it opens; 0: at once
  openOnClick?: boolean; // a click opens it and keeps it open
  className?: string; // more styles for the popover box
  side?: Side; // where it opens; "top" falls back to below when the window has no room above
};

export type Side = "top" | "bottom";
type Box = { top: number; bottom: number; left: number };
type Size = { width: number; height: number };
type Place = { top: number; left: number; side: Side };

export const HOVER_MS = 300; // the mouse rests this long on a trigger before a hover popover opens
const GAP = 6; // px between the trigger and the popover
const EDGE = 8; // px the popover keeps from the window's edges

// Where the popover goes: above or under the trigger, never past the window's left or right edge.
export function placeTip(at: Box, size: Size, side: Side, windowWidth: number): Place {
  const mostLeft = windowWidth - size.width - EDGE;
  const left = Math.max(EDGE, Math.min(at.left, mostLeft));
  const above = at.top - GAP - size.height;
  if (side === "top" && above >= EDGE) {
    return { top: above, left, side: "top" };
  }
  return { top: at.bottom + GAP, left, side: "bottom" };
}

export function Popover({
  trigger,
  children,
  delay = 0,
  openOnClick = false,
  className,
  side = "bottom",
}: Props) {
  const id = useId();
  const anchor = useRef<HTMLSpanElement>(null);
  const tip = useRef<HTMLSpanElement>(null);
  const hoverTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [held, setHeld] = useState(false); // opened by a click
  const [dismissed, setDismissed] = useState(false); // Escape hides it until the next hover, focus or click
  const [place, setPlace] = useState<Place>({ top: 0, left: 0, side });
  const open = (hovered || focused || held) && !dismissed;

  // The popover lives on <body> (a portal), so the page's scroll box can't clip it. placeTip puts it on its side of
  // the trigger, and it follows the trigger when something scrolls.
  useLayoutEffect(() => {
    if (!open) {
      return;
    }
    function follow(): void {
      if (anchor.current === null || tip.current === null) {
        return;
      }
      const size = { width: tip.current.offsetWidth, height: tip.current.offsetHeight };
      setPlace(placeTip(anchor.current.getBoundingClientRect(), size, side, window.innerWidth));
    }
    follow();
    window.addEventListener("scroll", follow, true); // true: any scroll box, not only the window
    window.addEventListener("resize", follow);
    return () => {
      window.removeEventListener("scroll", follow, true);
      window.removeEventListener("resize", follow);
    };
  }, [open, side]);

  useEffect(() => {
    if (!open) {
      return;
    }
    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        setDismissed(true);
        setHeld(false);
      }
    }
    function onPointerDown(event: PointerEvent): void {
      const target = event.target as Node;
      if (!anchor.current?.contains(target) && !tip.current?.contains(target)) {
        setHeld(false);
      }
    }
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    // Cleanup removes the listeners, so a second setup (StrictMode) leaves one each.
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [open]);

  // A hover timer still running when the popover goes away must not fire.
  useEffect(() => () => stopTimer(), []);

  function stopTimer(): void {
    if (hoverTimer.current !== null) {
      clearTimeout(hoverTimer.current);
      hoverTimer.current = null;
    }
  }

  function startHover(): void {
    setDismissed(false);
    if (delay === 0) {
      setHovered(true);
      return;
    }
    stopTimer();
    hoverTimer.current = setTimeout(() => setHovered(true), delay);
  }

  function endHover(): void {
    stopTimer();
    setHovered(false);
  }

  // React sends mouse enter and leave through the portal too, so moving from the trigger onto the popover keeps it
  // open. Focus and blur bubble in React, so the trigger inside gets them here.
  return (
    <span
      ref={anchor}
      className={styles.anchor}
      onMouseEnter={startHover}
      onMouseLeave={endHover}
      onFocus={() => {
        setFocused(true);
        setDismissed(false);
      }}
      onBlur={() => setFocused(false)}
      onClick={
        openOnClick
          ? (event) => {
              event.stopPropagation(); // not a click on what's around it
              setHeld(true);
              setDismissed(false);
            }
          : undefined
      }
    >
      {trigger(id)}
      {/* Always in the page, so the description is there before the first hover; `hidden` while closed. Showing it
          again restarts --pop-in. */}
      {createPortal(
        <span
          ref={tip}
          role="tooltip"
          id={id}
          className={`${styles.tip} ${className ?? ""}`}
          data-side={place.side}
          style={{ top: place.top, left: place.left }}
          hidden={!open}
        >
          {children}
        </span>,
        document.body,
      )}
    </span>
  );
}
