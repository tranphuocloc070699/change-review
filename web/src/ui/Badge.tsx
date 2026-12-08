// A small pill of text: a step's state ("Not in the project") or a decision ("Copied to project").
// With `help` (M15) it explains itself: on hover or keyboard focus a popover (role="tooltip") says what it means. The
// badge points to it with aria-describedby; Escape, blur or leaving both the badge and the popover hides it.
import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import styles from "./Badge.module.css";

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

type WithHelpProps = {
  className: string;
  children: ReactNode;
  help: HelpPart[];
};

const GAP = 6; // px between the badge and the popover
const EDGE = 8; // px the popover keeps from the window's edges

function BadgeWithHelp({ className, children, help }: WithHelpProps) {
  const id = useId();
  const badge = useRef<HTMLSpanElement>(null);
  const tip = useRef<HTMLSpanElement>(null);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [dismissed, setDismissed] = useState(false); // Escape hides it until the next hover or focus
  const [place, setPlace] = useState({ top: 0, left: 0 });
  const open = (hovered || focused) && !dismissed;

  // The popover lives on <body> (a portal), so the page's scroll box can't clip it. It is placed under the badge,
  // moved left when it would pass the window's right edge, and follows the badge when something scrolls.
  useLayoutEffect(() => {
    if (!open) {
      return;
    }
    function follow(): void {
      if (badge.current === null || tip.current === null) {
        return;
      }
      const at = badge.current.getBoundingClientRect();
      const width = tip.current.offsetWidth;
      const mostLeft = window.innerWidth - width - EDGE;
      setPlace({
        top: at.bottom + GAP,
        left: Math.max(EDGE, Math.min(at.left, mostLeft)),
      });
    }
    follow();
    window.addEventListener("scroll", follow, true); // true: any scroll box, not only the window
    window.addEventListener("resize", follow);
    return () => {
      window.removeEventListener("scroll", follow, true);
      window.removeEventListener("resize", follow);
    };
  }, [open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        setDismissed(true);
      }
    }
    document.addEventListener("keydown", onKeyDown);
    // Cleanup removes the listener, so a second setup (StrictMode) leaves one.
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open]);

  // React sends mouse enter and leave through the portal too, so moving from the badge onto the popover keeps it open.
  return (
    <span
      className={styles.anchor}
      onMouseEnter={() => {
        setHovered(true);
        setDismissed(false);
      }}
      onMouseLeave={() => setHovered(false)}
    >
      <span
        ref={badge}
        className={`${className} ${styles.explained}`}
        tabIndex={0}
        aria-describedby={id}
        onFocus={() => {
          setFocused(true);
          setDismissed(false);
        }}
        onBlur={() => setFocused(false)}
      >
        {children}
      </span>
      {/* Always in the page, so the description is there before the first hover; `hidden` while closed. Showing it
          again restarts --pop-in. */}
      {createPortal(
        <span
          ref={tip}
          role="tooltip"
          id={id}
          className={styles.help}
          style={{ top: place.top, left: place.left }}
          hidden={!open}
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
        </span>,
        document.body,
      )}
    </span>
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
