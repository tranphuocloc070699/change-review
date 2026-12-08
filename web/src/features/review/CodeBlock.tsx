// A file's code in a box, with syntax colors (M11). The colored spans are text, never HTML: `<img onerror=...>` in a
// file shows as those characters and never runs (PLAN M3, A3.3; M11, A11.3). No HTML from data anywhere (CONVENTIONS).
import { Code } from "../../ui/Code";
import { languageOf } from "../../ui/highlight";
import styles from "./CodeBlock.module.css";

type Props = {
  code: string;
  path: string; // "src/app/base.py": picks the language
};

export function CodeBlock({ code, path }: Props) {
  return (
    <pre className={styles.block}>
      <Code code={code} language={languageOf(path)} />
    </pre>
  );
}
