// The answer flows out at a steady pace (M34): an agent often sends 300 characters at once after a quiet second, and
// showing them all in one frame is the jump this is for. Each frame shows a share of what is still hidden, so a big
// burst catches up within about a second and a slow trickle shows as it comes. At the end the rest shows at once.
import { useEffect, useLayoutEffect, useRef, useState } from "react";

const CATCH_UP_MS = 300; // a backlog shrinks by about 1/e each 300 ms
const MIN_PER_MS = 1 / 8; // never slower than 125 characters a second

// How many characters to show after `ms` more milliseconds: 0 shown of 300, 16 ms -> 16.
export function nextShown(shown: number, total: number, ms: number): number {
  const hidden = total - shown;
  if (hidden <= 0) {
    return total;
  }
  const share = Math.ceil((hidden * ms) / CATCH_UP_MS); // a burst: big steps first, then smaller
  const least = Math.ceil(ms * MIN_PER_MS); // a trickle: still moves
  return Math.min(total, shown + Math.max(share, least, 1));
}

// `text` as shown on screen: while `streaming`, it grows each animation frame; after, it is all of it.
export function usePacedText(text: string, streaming: boolean): string {
  const [shown, setShown] = useState(0);
  const total = useRef(text.length);

  // The frame loop reads the newest length from here, so it doesn't restart on each piece.
  useLayoutEffect(() => {
    total.current = text.length;
  }, [text]);

  useEffect(() => {
    if (!streaming) {
      return;
    }
    let frame = 0;
    let last = performance.now();
    function tick(now: number): void {
      const ms = now - last;
      last = now;
      setShown((count) => nextShown(count, total.current, ms));
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [streaming]);

  return streaming ? text.slice(0, shown) : text;
}
