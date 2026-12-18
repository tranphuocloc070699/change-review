// A box that slides open and shut by height (round 7): the run box, its output, a question's Why. It stays in the page
// while shut, 0 px tall (so hidden), and `inert` keeps it out of reach then.
import type { HTMLAttributes, ReactNode } from "react";
import styles from "./Grow.module.css";

type Props = HTMLAttributes<HTMLElement> & {
  open: boolean;
  outerClassName?: string; // more styles for the part that grows (a margin)
  children: ReactNode;
};

// The rest (role, aria-label, className) goes on the inner box: the part that is 0 px tall while shut.
export function Grow({
  open,
  outerClassName,
  className,
  children,
  ...rest
}: Props) {
  return (
    <div
      className={`${styles.grow} ${outerClassName ?? ""}`}
      data-open={open}
      inert={!open}
    >
      <section className={`${styles.inner} ${className ?? ""}`} {...rest}>
        {children}
      </section>
    </div>
  );
}
