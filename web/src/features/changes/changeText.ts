// The words of the "what changed" notice and list (M26): the kind in plain words, the local time, the one line.
import type { FileChange } from "../../api/client";

export const KIND_LABEL: Record<FileChange["kind"], string> = {
  file: "your file", // a changed file of the change, on the after side (PLAN M27.5)
  review: "review", // a review file in notes_dir: "005-maven.review.json"
  photo: "photo taken", // `check` took photo "004" (M28)
};

// "2026-12-11T03:42:15.120Z" -> "10:42:15" in the browser's own time zone (here UTC+7), 24 hours.
export function clockTime(iso: string): string {
  const time = new Date(iso);
  const parts = [time.getHours(), time.getMinutes(), time.getSeconds()];
  return parts.map((part) => String(part).padStart(2, "0")).join(":");
}

// One burst as one line: "Updated 10:42:15 · maven.py (your file)", or "Updated 10:42:15 · 3 files".
export function noticeText(burst: FileChange[]): string {
  const first = burst[0];
  if (first === undefined) {
    return "";
  }
  const when = `Updated ${clockTime(first.time)}`;
  if (burst.length > 1) {
    return `${when} · ${burst.length} files`;
  }
  if (first.kind === "photo") {
    return `${when} · photo ${first.path} taken`; // "Updated 10:42:15 · photo 004 taken"
  }
  const name = first.path.split("/").pop() ?? first.path; // "src/app/maven.py" -> "maven.py"
  return `${when} · ${name} (${KIND_LABEL[first.kind]})`;
}

// The newest burst: the changes that share the first one's id (the list is newest first).
export function newestBurst(changes: FileChange[]): FileChange[] {
  const first = changes[0];
  if (first === undefined) {
    return [];
  }
  return changes.filter((change) => change.id === first.id);
}
