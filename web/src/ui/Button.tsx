// The page's pill button, in the mockup's three looks: ink (the main action), soft (grey fill), ghost (no fill).
import type { ButtonHTMLAttributes, ReactNode } from "react";
import styles from "./Button.module.css";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  look: "ink" | "soft" | "ghost";
  icon?: ReactNode; // a lucide icon, size 16
};

export function Button({ look, icon, children, className, ...rest }: Props) {
  return (
    <button
      type="button"
      className={`${styles.button} ${styles[look]} ${className ?? ""}`}
      {...rest}
    >
      {icon}
      {children}
    </button>
  );
}
