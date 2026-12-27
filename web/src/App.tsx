// The whole page: load the review, keep it live, and show it between the files panel and the chat. Features meet only
// here (CONVENTIONS): the file picked in the panel opens in the review, and a question's or a flow box's lines open
// beside it (M38).
// M30: `[` `]` `\` and the header button hide the side panels, so the code gets their width.
// M36: the run panel's Install hands its command to the chat column's terminal; when it ends well, the tests run again.
import { useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { useEvents } from "./api/useEvents";
import { runTests, usePicks, useReview } from "./api/queries";
import { ChatPanel } from "./features/chat/ChatPanel";
import { ChangesNotice } from "./features/changes/ChangesNotice";
import { useFreshChanges } from "./features/changes/useFreshChanges";
import { WhatChanged } from "./features/changes/WhatChanged";
import { FilesPanel } from "./features/files/FilesPanel";
import { NotesBox } from "./features/notes/NotesBox";
import { ChangePicker } from "./features/picks/ChangePicker";
import { PickAvatar } from "./features/picks/PickAvatar";
import { usePickSwitch } from "./features/picks/usePickSwitch";
import { FileView } from "./features/review/FileView";
import { ReviewPage } from "./features/review/ReviewPage";
import {
  type Hidden,
  type Panel,
  panelForKey,
  readHidden,
  saveHidden,
  toggle,
} from "./state/panels";
import { PanelSlot } from "./ui/PanelSlot";
import { PanelsButton } from "./ui/PanelsButton";
import styles from "./App.module.css";

// The Diagram and Questions tabs' code loads the first time each tab opens (M18, M38): React Flow is big.
const DiagramTab = lazy(async () => ({
  default: (await import("./features/diagram/DiagramTab")).DiagramTab,
}));
const QuestionsTab = lazy(async () => ({
  default: (await import("./features/questions/QuestionsTab")).QuestionsTab,
}));

export function App() {
  useEvents();
  const review = useReview();
  const [openFile, setOpenFile] = useState<string | null>(null);
  // What changed on disk outside the page (M26): the notice, the list and the files panel's highlight share it.
  const fresh = useFreshChanges();
  const changedPaths = fresh.showing
    ? fresh.latest.map((change) => change.path)
    : [];
  // The change picker (M28, M32): only with two or more choices; one choice is just the page as it was (M27).
  const picks = usePicks();
  const switcher = usePickSwitch(picks.data?.current);
  const choosing = picks.data !== undefined && picks.data.picks.length >= 2;
  // Which side panels are hidden (M30), as this browser saved them: {"files": true, "chat": false}.
  const [hidden, setHidden] = useState<Hidden>(readHidden);
  const queryClient = useQueryClient();
  // M36: the install command the terminal types: {command: "brew install go", id: 1734512345678}
  const [typed, setTyped] = useState<{ command: string; id: number } | null>(
    null,
  );

  function install(command: string): void {
    setTyped({ command, id: Date.now() });
    if (hidden.chat) {
      flip("chat"); // the terminal is in the chat column: show it
    }
  }

  function installEnded(code: number): void {
    if (code === 0) {
      // A refusal (a run already going on) needs no message here: that run's result shows in the panel.
      runTests(queryClient).catch(() => undefined);
    }
  }

  function flip(panel: Panel): void {
    setHidden((now) => {
      const next = toggle(now, panel);
      saveHidden(next);
      return next;
    });
  }

  // `[` `]` `\` anywhere on the page, except while you type in a box, the chat input or the terminal.
  useEffect(() => {
    function onKey(event: KeyboardEvent): void {
      const focus =
        document.activeElement instanceof HTMLElement
          ? document.activeElement
          : null;
      const panel = panelForKey(event, focus);
      if (panel === null) {
        return;
      }
      event.preventDefault();
      flip(panel);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (review.isPending) {
    return <p className={styles.note}>Loading the review…</p>;
  }
  if (review.isError) {
    return (
      <p role="alert" className={styles.note}>
        {review.error.message}
      </p>
    );
  }
  return (
    <div className={styles.frame}>
      <PanelSlot
        side="left"
        hidden={hidden.files}
        showLabel="Show Project files"
        keyHint="["
        onShow={() => flip("files")}
      >
        <FilesPanel
          selected={openFile}
          onPick={setOpenFile}
          changed={changedPaths}
        />
      </PanelSlot>
      {/* a hidden panel gives the code its width, past the usual 1040px */}
      <div className={styles.shell} data-wide={hidden.files || hidden.chat}>
        <ReviewPage
          view={review.data}
          openFile={openFile}
          onCloseFile={() => setOpenFile(null)}
          changesButton={
            // M32: only once something changed outside the page
            fresh.all.length > 0 ? <WhatChanged fresh={fresh} /> : undefined
          }
          panelsButton={
            <PanelsButton
              bothHidden={hidden.files && hidden.chat}
              onClick={() => flip("both")}
            />
          }
          changesNotice={<ChangesNotice fresh={fresh} />}
          picker={
            choosing
              ? (face: ReactNode) => (
                  <ChangePicker
                    picks={picks.data}
                    onPick={switcher.pick}
                    error={switcher.error}
                    face={face}
                  />
                )
              : undefined
          }
          avatar={
            choosing && switcher.shown !== undefined ? (
              <PickAvatar id={switcher.shown} />
            ) : undefined
          }
          dimmed={switcher.dimmed}
          onInstall={install}
          switched={switcher.switched}
          notesBox={
            <NotesBox
              missing={review.data.notes === null}
              stale={review.data.notes_stale}
            />
          }
          diagram={
            <Suspense
              fallback={<p className={styles.note}>Loading the flow…</p>}
            >
              <DiagramTab
                codeView={(path, lines) => (
                  <FileView key={path} path={path} marked={lines} />
                )}
              />
            </Suspense>
          }
          questions={
            <Suspense
              fallback={<p className={styles.note}>Loading the questions…</p>}
            >
              <QuestionsTab
                codeView={(path, lines) => (
                  <FileView key={path} path={path} marked={lines} />
                )}
              />
            </Suspense>
          }
        />
      </div>
      <PanelSlot
        side="right"
        hidden={hidden.chat}
        showLabel="Show the chat"
        keyHint="]"
        onShow={() => flip("chat")}
      >
        <ChatPanel typed={typed} onTypedEnded={installEnded} />
      </PanelSlot>
    </div>
  );
}
