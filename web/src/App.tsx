// The whole page: load the review, keep it live, and show it between the files panel and the chat. Features meet only
// here (CONVENTIONS): the file picked in the panel opens in the review.
import { useState } from "react";
import { useEvents } from "./api/useEvents";
import { useReview } from "./api/queries";
import { ChatPanel } from "./features/chat/ChatPanel";
import { FilesPanel } from "./features/files/FilesPanel";
import { ReviewPage } from "./features/review/ReviewPage";
import { ChatTargetProvider } from "./state/chatTarget";
import styles from "./App.module.css";

export function App() {
  useEvents();
  const review = useReview();
  const [openFile, setOpenFile] = useState<string | null>(null);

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
    <ChatTargetProvider>
      <div className={styles.frame}>
        <FilesPanel selected={openFile} onPick={setOpenFile} />
        <div className={styles.shell}>
          <ReviewPage
            view={review.data}
            openFile={openFile}
            onCloseFile={() => setOpenFile(null)}
          />
        </div>
        <ChatPanel />
      </div>
    </ChatTargetProvider>
  );
}
