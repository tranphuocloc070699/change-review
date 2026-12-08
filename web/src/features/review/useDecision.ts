// The state of one card's decision: is a click running, did the server refuse it, is the Reject reason box open.
// Steps and tests share it; what a click sends is the card's own `run`.
import { useState } from "react";
import type { Move } from "../../api/client";

export type RunMove = (move: Move, reason?: string) => Promise<unknown>;

export function useDecision(run: RunMove) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState(false);

  async function decide(move: Move, reason?: string): Promise<void> {
    setError(null);
    setPending(true);
    try {
      await run(move, reason);
      setRejecting(false);
    } catch (refused) {
      // A 409 from the server: "src/app/__init__.py differs from project-files. ..." shows under the buttons.
      setError(refused instanceof Error ? refused.message : String(refused));
    } finally {
      setPending(false);
    }
  }

  return {
    pending,
    error,
    rejecting,
    decide,
    startReject: () => setRejecting(true),
    cancelReject: () => setRejecting(false),
  };
}
