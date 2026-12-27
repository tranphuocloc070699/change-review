// The review: header, the tabs, and the picked tab's content; or a file from the files panel (M12).
// Changes: one card per changed file (M27). Diagram: the flow (M38); Questions: the questions (M18, M38); both made
// in App.tsx.
import { LayoutGroup, motion } from "motion/react";
import { type ReactNode, useState } from "react";
import type { ReviewView } from "../../api/client";
import { FileCard } from "./FileCard";
import { FileView } from "./FileView";
import type { Notice } from "./MoreMenu";
import { ReviewHeader } from "./ReviewHeader";
import { RunPanel } from "./RunPanel";
import styles from "./ReviewPage.module.css";
import { type TabId, Tabs } from "./Tabs";

type Props = {
  view: ReviewView;
  openFile: string | null; // "src/app/maven.py": picked in the files panel; shown as a last tab
  onCloseFile: () => void;
  diagram: ReactNode; // the Diagram tab's content (M38), made in App.tsx: features meet only there
  questions: ReactNode; // the Questions tab's content (M38), made in App.tsx
  changesButton?: ReactNode; // "What changed" in the header (M26), made in App.tsx
  panelsButton?: ReactNode; // "Hide side panels" in the header (M30), made in App.tsx
  changesNotice?: ReactNode; // "Updated 10:42:15 · maven.py (your file)" under the header (M26), made in App.tsx
  picker?: (face: ReactNode) => ReactNode; // the change picker; the avatar + title become its button (M32)
  notesBox?: ReactNode; // "Write notes with the agent" above the cards (M29), made in App.tsx
  avatar?: ReactNode; // the picked choice's avatar left of the title (M32), made in App.tsx
  dimmed?: boolean; // another choice is loading for more than 150 ms (M32): the old diff fades to .45
  switched?: number; // 2 after two switches (M32): the content is keyed on it, so the new cards rise in
  onInstall: (command: string) => void; // M36: the run panel's install command, for the terminal (App.tsx)
};

export function ReviewPage({
  view,
  openFile,
  onCloseFile,
  diagram,
  questions,
  changesButton,
  panelsButton,
  changesNotice,
  picker,
  notesBox,
  avatar,
  dimmed = false,
  switched = 0,
  onInstall,
}: Props) {
  const [picked, setPicked] = useState<"changes" | "diagram" | "questions">(
    "changes",
  );
  // A file you picked in the panel wins; Changes, Diagram or Questions closes it.
  const tab: TabId = openFile === null ? picked : "file";
  // One line under the header for a refusal that belongs to no card: "Run tests refused".
  const [notice, setNotice] = useState<Notice | null>(null);
  const tabs: { id: TabId; label: string }[] = [
    { id: "changes", label: `Changes · ${view.files.length}` },
    { id: "diagram", label: "Diagram" },
    { id: "questions", label: "Questions" },
  ];
  if (openFile !== null) {
    tabs.push({ id: "file", label: openFile.split("/").pop() ?? openFile });
  }

  function pickTab(id: TabId): void {
    if (id === "file") {
      return;
    }
    setPicked(id);
    onCloseFile();
  }

  return (
    <main className={styles.main}>
      <ReviewHeader
        view={view}
        onNotice={setNotice}
        extra={
          <>
            {changesButton}
            {panelsButton}
          </>
        }
        picker={picker}
        avatar={avatar}
      />
      {changesNotice}
      <RunPanel
        running={view.running}
        lastRun={view.last_run}
        onInstall={onInstall}
      />
      {notice !== null && (
        <div role="alert" aria-label={notice.label} className={styles.notice}>
          {notice.text}
        </div>
      )}
      <Tabs tabs={tabs} current={tab} onPick={pickTab} />
      {/* layoutScroll: the cards' layout moves (Card) measure inside this scrolling box, so a scroll is no move.
          LayoutGroup: a card that grows makes the cards below measure too, so they slide down. */}
      <LayoutGroup>
        <motion.section
          layoutScroll
          role="tabpanel"
          id={`panel-${tab}`}
          aria-labelledby={`tab-${tab}`}
          aria-busy={dimmed}
          className={styles.panel}
          data-dimmed={dimmed}
        >
          {/* A new key after each switch remounts the content: the cards rise 8 px (not 28) on another choice. */}
          <div
            key={switched}
            className={switched > 0 ? styles.switched : styles.content}
          >
            {openFile !== null ? (
              <FileView key={openFile} path={openFile} marked={null} />
            ) : tab === "diagram" ? (
              diagram
            ) : tab === "questions" ? (
              questions
            ) : view.files.length === 0 ? (
              // The server refuses to start with nothing changed (PLAN M27.1); this only shows if that ever slips.
              <p className={styles.empty}>Nothing changed: no file to show.</p>
            ) : (
              <>
                {notesBox}
                {view.files.map((file, index) => (
                  <FileCard key={file.path} file={file} index={index} />
                ))}
              </>
            )}
          </div>
        </motion.section>
      </LayoutGroup>
    </main>
  );
}
