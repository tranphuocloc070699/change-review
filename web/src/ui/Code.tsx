// Code with syntax colors (M11): each token is a <span> holding text, so `<img onerror=...>` in a file still shows as
// those characters and never runs (A3.3, A11.3). Until Shiki has loaded, and for an unknown language, plain text.
import { Fragment } from "react";
import { useTokens, type Language, type Token } from "./highlight";

type Props = {
  code: string;
  language: Language | null; // from languageOf("src/app/base.py") -> "python"
};

export function Code({ code, language }: Props) {
  const lines = useTokens(code, language);
  if (lines === null) {
    return <code>{code}</code>;
  }
  return (
    <code>
      {lines.map((line, index) => (
        // Lines never move, so the index is a stable key.
        <Fragment key={index}>
          {index > 0 && "\n"}
          <TokenSpans tokens={line} />
        </Fragment>
      ))}
    </code>
  );
}

/** One line's tokens. The diff view (M12) uses it for one row at a time. */
export function TokenSpans({ tokens }: { tokens: Token[] }) {
  return tokens.map((token, index) => (
    <span
      key={index}
      style={{
        color: token.color,
        fontStyle: token.italic ? "italic" : undefined,
      }}
    >
      {token.text}
    </span>
  ));
}
