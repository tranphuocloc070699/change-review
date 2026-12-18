// An agent's answer as markdown (GitHub style: tables, lists, code). Raw HTML in the answer is dropped, never run.
// A fenced block with a language (```python) gets syntax colors (M11), as text spans like the cards.
// M34: Streamdown, not react-markdown. While the answer streams, a half-written `**bo` or an open ``` shows as bold
// or code, never as raw symbols, and new words fade in.
import type { ReactNode } from "react";
import { Streamdown, type Components, type StreamdownProps } from "streamdown";
import { Code } from "../../ui/Code";
import { languageOfFence } from "../../ui/highlight";
import styles from "./ChatMarkdown.module.css";

type Props = {
  text: string;
  streaming?: boolean; // the answer is still coming
};

// No `rehype-raw`: HTML in the answer is left out (skipHtml), as before (CONVENTIONS: no HTML from data).
const REHYPE: StreamdownProps["rehypePlugins"] = [];
// Streamdown's own parts are Tailwind boxes (`strong` is a styled <span>); these are the plain tags, styled by
// ChatMarkdown.module.css as before.
const COMPONENTS: Components = {
  code: FencedCode,
  pre: Pre,
  strong: "strong",
  em: "em",
  a: "a",
  p: "p",
  ul: "ul",
  ol: "ol",
  li: "li",
  h1: "h1",
  h2: "h2",
  h3: "h3",
  h4: "h4",
  h5: "h5",
  h6: "h6",
  blockquote: "blockquote",
  hr: "hr",
  table: "table",
  thead: "thead",
  tbody: "tbody",
  tr: "tr",
  th: "th",
  td: "td",
};
const FADE = { animation: "fadeIn", duration: 150, sep: "word" } as const;

export function ChatMarkdown({ text, streaming = false }: Props) {
  return (
    <div className={styles.markdown}>
      <Streamdown
        mode={streaming ? "streaming" : "static"}
        isAnimating={streaming}
        animated={streaming ? FADE : false}
        rehypePlugins={REHYPE}
        components={COMPONENTS}
        controls={false}
        skipHtml
      >
        {text}
      </Streamdown>
    </div>
  );
}

// Streamdown hands the same props to a component given for one tag and for any tag, so these take what both have.
type TagProps = { className?: unknown; children?: ReactNode; node?: unknown };

// A plain box for a fenced block: no header or buttons (the cards show code the same way).
function Pre({ children }: TagProps) {
  return <pre>{children}</pre>;
}

// A fenced block's language comes as className "language-python"; inline `code` has none.
function FencedCode({ className, children }: TagProps) {
  const classes = typeof className === "string" ? className : undefined;
  const fence = /language-(\S+)/.exec(classes ?? "")?.[1]; // "python"
  if (fence === undefined || typeof children !== "string") {
    return <code className={classes}>{children}</code>;
  }
  const code = children.replace(/\n$/, ""); // the block's text ends with one newline
  return <Code code={code} language={languageOfFence(fence)} />;
}
