// After Done: the report the terminal agent got. Wait mode: a pill (the agent has it); else Reopen goes back.
import { useQueryClient } from "@tanstack/react-query";
import { CheckCheck, RotateCcw } from "lucide-react";
import { useState } from "react";
import { reopenReview } from "../../api/queries";
import { Button } from "../../ui/Button";
import styles from "./DonePanel.module.css";

type Props = {
  report: string;
  wait: boolean; // `open --wait`: the command ended and the agent has the report
};

const ICON = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

export function DonePanel({ report, wait }: Props) {
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  async function reopen(): Promise<void> {
    try {
      await reopenReview(queryClient);
    } catch (refused) {
      setError(refused instanceof Error ? refused.message : String(refused));
    }
  }

  return (
    <section role="region" aria-label="Report" className={styles.panel}>
      <div className={styles.top}>
        <h2 className={styles.title}>Report</h2>
        {wait ? (
          <span className={styles.pill}>
            <CheckCheck {...ICON} />
            Sent · the agent waits for your prompt
          </span>
        ) : (
          <Button
            look="soft"
            icon={<RotateCcw {...ICON} />}
            onClick={() => void reopen()}
          >
            Reopen
          </Button>
        )}
      </div>
      <pre className={styles.report}>{report}</pre>
      {error !== null && (
        <div role="alert" className={styles.error}>
          {error}
        </div>
      )}
    </section>
  );
}
