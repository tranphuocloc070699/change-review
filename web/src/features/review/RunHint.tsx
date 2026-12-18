// When Run tests can't run (M33), the run panel shows why: the tool to install, how to set up tests, or the setups
// it found. A link in the text opens in a new tab; Retry runs again (after you installed the tool); with two setups or
// more, one button per setup runs it, and the server keeps your pick for the next runs.
// M36: `Install cargo` / `Set up pytest` open a dialog with the command; its Install hands it to the terminal.
import { useQueryClient } from "@tanstack/react-query";
import { Download, Play, RotateCw } from "lucide-react";
import { useState } from "react";
import type { InstallOffer, RunResult } from "../../api/client";
import { runTests } from "../../api/queries";
import { Button } from "../../ui/Button";
import { InstallDialog } from "./InstallDialog";
import { Linked } from "./Linked";
import styles from "./RunHint.module.css";

type Props = {
  result: RunResult; // a result with `hint`: nothing ran
  running: boolean;
  onInstall: (command: string) => void; // runs it in the page's terminal (App.tsx)
};

export function RunHint({ result, running, onInstall }: Props) {
  const queryClient = useQueryClient();
  const [refused, setRefused] = useState<string | null>(null);
  const [asking, setAsking] = useState<InstallOffer | null>(null); // the offer whose dialog is open

  async function run(folder?: string): Promise<void> {
    setRefused(null);
    try {
      await runTests(queryClient, folder);
    } catch (error) {
      setRefused(error instanceof Error ? error.message : String(error));
    }
  }

  return (
    <div className={styles.hint}>
      {(result.hint ?? "").split("\n").map((line, place) => (
        <p key={place} className={place === 0 ? styles.first : styles.line}>
          <Linked text={line} />
        </p>
      ))}
      <div className={styles.actions}>
        {result.install.map((offer) => (
          <Button
            key={offer.label}
            look="ink"
            icon={<Download size={16} strokeWidth={1.75} aria-hidden="true" />}
            disabled={running}
            onClick={() => setAsking(offer)}
          >
            {offer.label}
          </Button>
        ))}
        {result.setups.map((setup) => (
          <Button
            key={setup.folder}
            look="soft"
            icon={<Play size={16} strokeWidth={1.75} aria-hidden="true" />}
            disabled={running}
            title={`found ${setup.because}`}
            onClick={() => void run(setup.folder)}
          >
            {setupName(setup.command, setup.folder)}
          </Button>
        ))}
        {result.setups.length === 0 && (
          <Button
            look="soft"
            icon={<RotateCw size={16} strokeWidth={1.75} aria-hidden="true" />}
            disabled={running}
            onClick={() => void run()}
          >
            Retry
          </Button>
        )}
      </div>
      {asking !== null && (
        <InstallDialog
          offer={asking}
          onCancel={() => setAsking(null)}
          onInstall={(command) => {
            setAsking(null);
            onInstall(command);
          }}
        />
      )}
      {refused !== null && (
        <p role="alert" className={styles.line}>
          {refused}
        </p>
      )}
    </div>
  );
}

// ["npm", "test"], "web" -> "npm test in web"; at the top -> "npm test at the top".
function setupName(command: string[], folder: string): string {
  const where = folder === "." ? "at the top" : `in ${folder}`;
  return `${command.join(" ")} ${where}`;
}
