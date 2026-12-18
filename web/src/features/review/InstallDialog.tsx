// "Install cargo?" (M36): the exact command, where the tool goes and what it changes in the project, before anything
// runs. Install hands the command to the page's terminal (App.tsx), where you see it run and answer its questions.
// A native <dialog> opened with showModal(): focus moves in, Escape cancels, the page behind can't be clicked.
import { Download, X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { InstallOffer } from "../../api/client";
import { Button } from "../../ui/Button";
import styles from "./InstallDialog.module.css";
import { Linked } from "./Linked";

type Props = {
  offer: InstallOffer;
  onCancel: () => void;
  onInstall: (command: string) => void;
};

export function InstallDialog({ offer, onCancel, onInstall }: Props) {
  const box = useRef<HTMLDialogElement>(null);
  const title = `${offer.label}?`; // "Install cargo?", "Set up pytest?"
  // "Install cargo" -> "Install"; "Set up pytest" -> "Set up"
  const verb = offer.label.startsWith("Set up") ? "Set up" : "Install";

  useEffect(() => {
    const dialog = box.current;
    if (dialog === null) {
      return;
    }
    dialog.showModal();
    return () => dialog.close();
  }, []);

  return (
    <dialog
      ref={box}
      className={styles.dialog}
      aria-labelledby="install-title"
      onClose={onCancel}
    >
      <h2 id="install-title" className={styles.title}>
        {title}
      </h2>
      {offer.command === null ? (
        <p className={styles.text}>
          <Linked text={offer.needs ?? ""} />
        </p>
      ) : (
        <>
          <p className={styles.text}>
            It runs in the terminal, where you can answer its questions:
          </p>
          <pre className={styles.command}>
            <code>{offer.command}</code>
          </pre>
          <p className={styles.note}>{`It installs to ${offer.folder}.`}</p>
          {offer.changes !== null && offer.changes !== undefined && (
            <p className={styles.note}>{offer.changes}</p>
          )}
        </>
      )}
      <div className={styles.actions}>
        <Button
          look="soft"
          icon={<X size={16} strokeWidth={1.75} aria-hidden="true" />}
          onClick={onCancel}
        >
          {offer.command === null ? "Close" : "Cancel"}
        </Button>
        {offer.command !== null && (
          <Button
            look="ink"
            icon={<Download size={16} strokeWidth={1.75} aria-hidden="true" />}
            onClick={() => onInstall(offer.command ?? "")}
          >
            {verb}
          </Button>
        )}
      </div>
    </dialog>
  );
}
