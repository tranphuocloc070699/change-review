// One card on the page: a step or a test. An <article> named by `label`, so tests and screen readers find it by name.
// It rises in when it mounts (the n-th card a little later), and slides to its new place when a card above it grows
// or shrinks (motion `layout="position"`, PLAN 2.9; off with reduced motion).
import { motion, useReducedMotion } from "motion/react";
import type { ReactNode } from "react";
import { SPRING } from "./spring";
import styles from "./Card.module.css";

export type CardTone = "open" | "pass" | "accent" | "fail";

type Props = {
  label: string; // "TestCase and Adapter": the article's accessible name (PLAN 6.5)
  tone?: CardTone; // the border: grey while open, green when accepted, blue when typed, red when rejected
  index?: number; // 2 for the third card in the list: it rises 2 × --stagger after the first
  children: ReactNode;
};

const MOST_STAGGERED = 8; // the 20th card starts with the 9th, so a long list doesn't wait

export function Card({ label, tone = "open", index = 0, children }: Props) {
  const still = useReducedMotion();
  const step = Math.min(index, MOST_STAGGERED);
  return (
    <motion.article
      aria-label={label}
      className={`${styles.card} ${styles[tone]}`}
      style={{ animationDelay: `calc(${step} * var(--stagger))` }}
      layout={still === true ? false : "position"}
      transition={SPRING}
    >
      {children}
    </motion.article>
  );
}
