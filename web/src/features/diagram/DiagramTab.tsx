// The Diagram tab (M38; the file map of M18 is gone): how the change runs, one flow per feature, as the agent drew it.
// Left: the flow; right: the picked box's card. With two flows or more, a button per feature picks one.
// A box's "Show the code" swaps the flow for the code, its lines marked; "Back to flow" puts the flow back with the
// same box picked. Loaded with React.lazy (App.tsx), so the first page load doesn't pay for React Flow.
import { ArrowLeft } from "lucide-react";
import { type ReactNode, useState } from "react";
import { useFlows } from "../../api/queries";
import { Button } from "../../ui/Button";
import { BoxCard } from "./BoxCard";
import styles from "./DiagramTab.module.css";
import { FlowChart } from "./FlowChart";

// {path: "src/app/maven.py", lines: [7, 8]}: the code a box opened
type Lines = { path: string; lines: [number, number] };

type Props = {
  codeView: (path: string, lines: [number, number]) => ReactNode; // the file view, made in App.tsx
};

export function DiagramTab({ codeView }: Props) {
  const flows = useFlows();
  const [shown, setShown] = useState(0); // the flow shown, from 0
  const [picked, setPicked] = useState(1); // the picked box's place in it, from 1
  const [code, setCode] = useState<Lines | null>(null); // null: the flow shows

  if (flows.isError) {
    return (
      <div role="alert" className={styles.empty}>
        {flows.error.message}
      </div>
    );
  }
  if (flows.data === undefined) {
    return <p className={styles.empty}>Loading the flow…</p>;
  }
  if (flows.data.length === 0) {
    return <p className={styles.empty}>No flow for this change.</p>;
  }
  const index = Math.min(shown, flows.data.length - 1);
  const flow = flows.data[index];
  if (flow === undefined) {
    return null;
  }
  const box = Math.min(picked, flow.boxes.length); // the agent may have rewritten the flow with fewer boxes

  function pickFlow(next: number): void {
    setShown(next);
    setPicked(1);
    setCode(null);
  }

  return (
    <div className={styles.frame}>
      {flows.data.length > 1 && (
        <div role="group" aria-label="Features" className={styles.features}>
          {flows.data.map((one, place) => (
            <Button
              key={`${place}-${one.feature ?? ""}`}
              look={place === index ? "ink" : "ghost"}
              aria-pressed={place === index}
              onClick={() => pickFlow(place)}
            >
              {one.feature ?? `Flow ${place + 1}`}
            </Button>
          ))}
        </div>
      )}
      <div className={styles.tab} data-code={code !== null}>
        {code === null ? (
          <div key="flow" className={styles.swap}>
            <FlowChart flow={flow} picked={box} onPick={setPicked} />
          </div>
        ) : (
          <div key="code" className={`${styles.swap} ${styles.code}`}>
            <div className={styles.backs}>
              <Button
                look="ghost"
                icon={
                  <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
                }
                onClick={() => setCode(null)}
              >
                Back to flow
              </Button>
            </div>
            {codeView(code.path, code.lines)}
          </div>
        )}
        <BoxCard
          flow={flow}
          n={box}
          onPick={setPicked}
          onShowCode={(path, lines) => setCode({ path, lines })}
        />
      </div>
    </div>
  );
}
