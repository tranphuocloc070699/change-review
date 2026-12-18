// A small pill of text: what the change does to a file ("new", "changed", "deleted").
// With `help` (M15) it explains itself: on hover or keyboard focus a Popover says what it means.
import type { ReactNode } from "react";
import styles from "./Badge.module.css";
import { Popover } from "./Popover";

export type BadgeTone = "gray" | "pass" | "warn" | "fail" | "accent";

// A string is text; { path } is a file path, shown in monospace: ["Your project's ", { path: "src/app/base.py" }, "."]
export type HelpPart = string | { path: string };

type Props = {
  tone: BadgeTone;
  children: ReactNode;
  help?: HelpPart[];
};

export function Badge({ tone, children, help }: Props) {
  const className = `${styles.badge} ${styles[tone]}`;
  if (help === undefined) {
    return <span className={className}>{children}</span>;
  }
  return (
    <BadgeWithHelp className={className} help={help}>
      {children}
    </BadgeWithHelp>
  );
}

function BadgeWithHelp({
  className,
  children,
  help,
}: {
  className: string;
  children: ReactNode;
  help: HelpPart[];
}) {
  return (
    <Popover
      trigger={(tipId) => (
        <span
          className={`${className} ${styles.explained}`}
          tabIndex={0}
          aria-describedby={tipId}
        >
          {children}
        </span>
      )}
    >
      {help.map((part, index) =>
        typeof part === "string" ? (
          part
        ) : (
          <code key={index} className={styles.path}>
            {breakAfterSlash(part.path)}
          </code>
        ),
      )}
    </Popover>
  );
}

// "src/app/base.py" -> src/<wbr>app/<wbr>base.py: the line may break only there.
function breakAfterSlash(path: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const names = path.split("/");
  names.forEach((name, index) => {
    nodes.push(name);
    if (index < names.length - 1) {
      nodes.push("/", <wbr key={index} />);
    }
  });
  return nodes;
}
