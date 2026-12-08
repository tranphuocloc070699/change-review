// An agent's answer as markdown (GitHub style: tables, lists, code). Raw HTML in the answer is dropped, never run.
// A fenced block with a language (```python) gets syntax colors (M11), as text spans like the cards.
import type { ComponentProps } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { Code } from "../../ui/Code";
import { languageOfFence } from "../../ui/highlight";
import styles from "./ChatMarkdown.module.css";

type Props = {
  text: string;
};

const PLUGINS = [remarkGfm];
const COMPONENTS: Components = { code: FencedCode };

export function ChatMarkdown({ text }: Props) {
  return (
    <div className={styles.markdown}>
      <Markdown remarkPlugins={PLUGINS} components={COMPONENTS} skipHtml>
        {text}
      </Markdown>
    </div>
  );
}

// react-markdown gives a fenced block's language as className "language-python"; inline `code` has none.
function FencedCode({ className, children }: ComponentProps<"code">) {
  const fence = /^language-(\S+)$/.exec(className ?? "")?.[1]; // "python"
  if (fence === undefined || typeof children !== "string") {
    return <code className={className}>{children}</code>;
  }
  const code = children.replace(/\n$/, ""); // the block's text ends with one newline
  return <Code code={code} language={languageOfFence(fence)} />;
}
