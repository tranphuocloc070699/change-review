// "Done, send to agent" in the header: ends the review and sends the report. Waits until nothing is open.
import { useQueryClient } from "@tanstack/react-query";
import { Send } from "lucide-react";
import { useState } from "react";
import type { ReviewView } from "../../api/client";
import { sendDone } from "../../api/queries";
import { Button } from "../../ui/Button";
import type { Notice } from "./MoreMenu";

type Props = {
  view: ReviewView;
  onNotice: (notice: Notice | null) => void;
};

export function DoneButton({ view, onNotice }: Props) {
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);

  async function done(): Promise<void> {
    onNotice(null);
    setPending(true);
    try {
      await sendDone(queryClient);
    } catch (refused) {
      onNotice({
        tone: "error",
        label: "Done refused",
        text: refused instanceof Error ? refused.message : "",
      });
    } finally {
      setPending(false);
    }
  }

  return (
    <Button
      look="ink"
      icon={<Send size={16} strokeWidth={1.75} aria-hidden="true" />}
      disabled={view.open_count > 0 || view.done || pending}
      title={
        view.open_count > 0
          ? `${view.open_count} still open: decide each one first`
          : undefined
      }
      onClick={() => void done()}
    >
      Done, send to agent
    </Button>
  );
}
