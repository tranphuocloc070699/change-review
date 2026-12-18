// What the change does to a file, as a badge that explains itself (M15): "new" / "changed" / "deleted" on a file card,
// "New file" / "Changed" / "Deleted" / "Not in this change" in the file view (`long`). One table for both, so the
// colors and the help text can't drift apart.
import { Badge, type BadgeTone } from "../../ui/Badge";
import { fileKindHelp, type FileKind } from "./badgeHelp";

const KIND: Record<FileKind, { short: string; long: string; tone: BadgeTone }> = {
  new: { short: "new", long: "New file", tone: "pass" },
  changed: { short: "changed", long: "Changed", tone: "warn" },
  deleted: { short: "deleted", long: "Deleted", tone: "fail" },
  none: { short: "not in this change", long: "Not in this change", tone: "gray" },
};

type Props = {
  kind: FileKind; // "changed"
  path: string; // "src/app/maven.py": named in the help text
  long?: boolean; // true in the file view: "New file" instead of "new"
};

export function KindBadge({ kind, path, long = false }: Props) {
  const badge = KIND[kind];
  return (
    <Badge tone={badge.tone} help={fileKindHelp(kind, path)}>
      {long ? badge.long : badge.short}
    </Badge>
  );
}
