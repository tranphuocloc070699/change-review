// A panel's resize edge: drag it, or focus it and use the arrow keys, to make the panel wider or narrower.
// The chat's edge is on its left (moving left widens it), the files panel's on its right (moving right widens it).
import type { KeyboardEvent, PointerEvent } from "react";
import { useRef } from "react";
import styles from "./ResizeEdge.module.css";

type Props = {
  label: string; // "Resize the chat panel" (PLAN 6.5)
  grows: "left" | "right"; // the way that widens the panel
  width: number;
  min: number; // 200
  max: number; // 640
  onWidth: (width: number) => void;
};

const KEY_STEP = 10; // px per arrow key press

export function ResizeEdge({ label, grows, width, min, max, onWidth }: Props) {
  // Where the drag started: the pointer's x and the width then.
  const drag = useRef<{ x: number; width: number } | null>(null);
  const sign = grows === "left" ? -1 : 1; // +1: moving right widens

  function clamp(next: number): number {
    return Math.min(max, Math.max(min, next));
  }

  function onPointerDown(event: PointerEvent<HTMLDivElement>): void {
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, width };
  }

  function onPointerMove(event: PointerEvent<HTMLDivElement>): void {
    if (drag.current === null) {
      return;
    }
    const moved = event.clientX - drag.current.x; // px to the right
    onWidth(clamp(drag.current.width + sign * moved));
  }

  function onPointerUp(): void {
    drag.current = null;
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if (event.key === "ArrowLeft") {
      onWidth(clamp(width - sign * KEY_STEP));
      event.preventDefault();
    }
    if (event.key === "ArrowRight") {
      onWidth(clamp(width + sign * KEY_STEP));
      event.preventDefault();
    }
  }

  return (
    <div
      role="separator"
      aria-label={label}
      aria-orientation="vertical"
      aria-valuenow={width}
      aria-valuemin={min}
      aria-valuemax={max}
      tabIndex={0}
      className={grows === "left" ? styles.onLeft : styles.onRight}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onKeyDown={onKeyDown}
    />
  );
}
