// The review: header, the two tabs, and the cards of the picked tab; or a file from the files panel (M12).
import { LayoutGroup, motion } from "motion/react";
import { useState } from "react";
import type { ReviewView } from "../../api/client";
import { DonePanel } from "./DonePanel";
import { FileView } from "./FileView";
import type { Notice } from "./MoreMenu";
import { ReviewHeader } from "./ReviewHeader";
import { RunPanel } from "./RunPanel";
import styles from "./ReviewPage.module.css";
import { StepCard } from "./StepCard";
import { type TabId, Tabs } from "./Tabs";
import { TestCard } from "./TestCard";

type Props = {
  view: ReviewView;
  openFile: string | null; // "src/app/maven.py": picked in the files panel; shown as a third tab
  onCloseFile: () => void;
};

export function ReviewPage({ view, openFile, onCloseFile }: Props) {
  const [picked, setPicked] = useState<"changes" | "tests">("changes");
  // A file you picked in the panel wins; Changes or Tests closes it.
  const tab: TabId = openFile === null ? picked : "file";
  // One line under the header for what belongs to no card: Accept all stopped, or the notes of Accept all tests.
  const [notice, setNotice] = useState<Notice | null>(null);
  // After Done the cards give way to the report; a file you pick still opens, next to a Report tab.
  const report = view.done ? view.report : null;
  const tabs: { id: TabId; label: string }[] =
    report !== null
      ? [{ id: "report", label: "Report" }]
      : [
          { id: "changes", label: `Changes · ${view.steps.length}` },
          { id: "tests", label: `Tests · ${view.tests.length}` },
        ];
  if (openFile !== null) {
    tabs.push({ id: "file", label: openFile.split("/").pop() ?? openFile });
  }

  function pickTab(id: TabId): void {
    if (id === "file") {
      return;
    }
    if (id !== "report") {
      setPicked(id);
    }
    onCloseFile();
  }

  return (
    <main className={styles.main}>
      <ReviewHeader view={view} onNotice={setNotice} />
      <RunPanel running={view.running} lastRun={view.last_run} />
      {view.read_only && (
        <div role="status" className={styles.banner}>
          Read-only: change {view.newer_change} is newer. Ask your agent for a
          new change to redo it.
        </div>
      )}
      {notice !== null && (
        <div
          role={notice.tone === "error" ? "alert" : "note"}
          aria-label={notice.label}
          className={notice.tone === "error" ? styles.notice : styles.warning}
        >
          {notice.text}
        </div>
      )}
      {report !== null && openFile === null ? (
        <DonePanel report={report} wait={view.wait} />
      ) : (
        <>
          <Tabs tabs={tabs} current={tab} onPick={pickTab} />
          {/* layoutScroll: the cards' layout moves (Card) measure inside this scrolling box, so a scroll is no move.
              LayoutGroup: a card that grows makes the cards below measure too, so they slide down. */}
          <LayoutGroup>
            <motion.section
              layoutScroll
              role="tabpanel"
              id={`panel-${tab}`}
              aria-labelledby={`tab-${tab}`}
              className={styles.panel}
            >
              {openFile !== null ? (
                <FileView key={openFile} path={openFile} view={view} />
              ) : tab === "changes" ? (
                <>
                  <p className={styles.hint}>
                    Each step is one file. Accept copies it into the project; or
                    type it yourself and click I typed it.
                  </p>
                  {view.steps.map((step, index) => (
                    <StepCard key={step.id} step={step} number={index + 1} />
                  ))}
                </>
              ) : (
                <>
                  <p className={styles.hint}>
                    Accept writes the test into the project with the ai_generated
                    mark; you take the mark off once you've read it.
                  </p>
                  {view.tests.map((test, index) => (
                    <TestCard key={test.name} test={test} index={index} />
                  ))}
                </>
              )}
            </motion.section>
          </LayoutGroup>
        </>
      )}
    </main>
  );
}
