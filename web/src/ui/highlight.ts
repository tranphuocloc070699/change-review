// Syntax colors (M11): Shiki turns code into tokens, each with a color from tokens.css (`var(--syn-keyword)`), so the
// theme switch (M10) recolors code by itself. Only the languages below ship, each in its own chunk, all from
// 127.0.0.1. Shiki gives tokens, not HTML: React puts each one in a <span> as text (no HTML from data, CONVENTIONS).
import { useEffect, useState } from "react";
import type { HighlighterCore, ThemeRegistration } from "shiki/core";

export type Token = { text: string; color: string | undefined; italic: boolean };

// One line of code -> its tokens. A line with no code is [].
export type TokenLines = Token[][];

// The languages that ship, each loaded the first time a file needs it. Not `just`: its grammar is 1 MB.
const LANGUAGES = {
  python: () => import("shiki/langs/python.mjs"),
  typescript: () => import("shiki/langs/typescript.mjs"),
  tsx: () => import("shiki/langs/tsx.mjs"),
  javascript: () => import("shiki/langs/javascript.mjs"),
  jsx: () => import("shiki/langs/jsx.mjs"),
  json: () => import("shiki/langs/json.mjs"),
  toml: () => import("shiki/langs/toml.mjs"),
  yaml: () => import("shiki/langs/yaml.mjs"),
  java: () => import("shiki/langs/java.mjs"),
  shellscript: () => import("shiki/langs/shellscript.mjs"),
  css: () => import("shiki/langs/css.mjs"),
  markdown: () => import("shiki/langs/markdown.mjs"),
  sql: () => import("shiki/langs/sql.mjs"),
  html: () => import("shiki/langs/html.mjs"),
  ini: () => import("shiki/langs/ini.mjs"),
  xml: () => import("shiki/langs/xml.mjs"),
  dotenv: () => import("shiki/langs/dotenv.mjs"),
  // M20: every test language, plus the ones the playground repos use.
  csharp: () => import("shiki/langs/csharp.mjs"),
  rust: () => import("shiki/langs/rust.mjs"),
  dart: () => import("shiki/langs/dart.mjs"),
  php: () => import("shiki/langs/php.mjs"),
  swift: () => import("shiki/langs/swift.mjs"),
  go: () => import("shiki/langs/go.mjs"),
  kotlin: () => import("shiki/langs/kotlin.mjs"),
  ruby: () => import("shiki/langs/ruby.mjs"),
};

export type Language = keyof typeof LANGUAGES; // "python"

// File name -> Shiki's language id. Anything else stays plain text.
const BY_EXTENSION: Record<string, Language> = {
  py: "python",
  ts: "typescript",
  tsx: "tsx",
  js: "javascript",
  mjs: "javascript",
  jsx: "jsx",
  json: "json",
  toml: "toml",
  yaml: "yaml",
  yml: "yaml",
  java: "java",
  sh: "shellscript",
  bash: "shellscript",
  zsh: "shellscript",
  css: "css",
  md: "markdown",
  sql: "sql",
  html: "html",
  ini: "ini",
  cs: "csharp",
  rs: "rust",
  dart: "dart",
  php: "php",
  swift: "swift",
  go: "go",
  kt: "kotlin",
  kts: "kotlin",
  rb: "ruby",
};
const BY_NAME: Record<string, Language> = {
  ".env": "dotenv",
  "pom.xml": "xml",
  Gemfile: "ruby",
  Rakefile: "ruby",
};
// What a chat answer's ```lang may say -> the same ids.
const ALIASES: Record<string, Language> = {
  python: "python",
  typescript: "typescript",
  javascript: "javascript",
  shell: "shellscript",
  shellscript: "shellscript",
  console: "shellscript",
  markdown: "markdown",
  xml: "xml",
  dotenv: "dotenv",
  csharp: "csharp",
  "c#": "csharp",
  rust: "rust",
  dart: "dart",
  php: "php",
  swift: "swift",
  go: "go",
  golang: "go",
  kotlin: "kotlin",
  ruby: "ruby",
};


// The mockup's seven colors, by TextMate scope. The values are tokens.css variables, never hex (CONVENTIONS).
const SYN_THEME: ThemeRegistration = {
  name: "syn",
  type: "light", // only a label: the colors are variables, so both themes use this one theme
  colors: { "editor.foreground": "var(--ink)", "editor.background": "var(--canvas)" },
  tokenColors: [
    {
      scope: ["keyword", "storage", "keyword.operator.logical", "keyword.operator.new", "variable.language"],
      settings: { foreground: "var(--syn-keyword)" },
    },
    { scope: ["keyword.operator", "punctuation"], settings: { foreground: "var(--ink)" } },
    { scope: ["string", "string.quoted.docstring"], settings: { foreground: "var(--syn-string)" } },
    {
      scope: ["comment", "string.quoted.docstring.multi", "punctuation.definition.comment"],
      settings: { foreground: "var(--syn-comment)", fontStyle: "italic" },
    },
    {
      scope: ["constant.numeric", "constant.language", "constant.character"],
      settings: { foreground: "var(--syn-number)" },
    },
    {
      scope: ["entity.name.function", "support.function", "meta.function-call.generic"],
      settings: { foreground: "var(--syn-function)" },
    },
    {
      scope: ["entity.name.type", "entity.name.class", "support.class", "support.type", "entity.other.inherited-class"],
      settings: { foreground: "var(--syn-type)" },
    },
    {
      scope: ["meta.function.decorator", "entity.name.function.decorator", "punctuation.definition.decorator"],
      settings: { foreground: "var(--syn-decorator)" },
    },
  ],
};

let highlighter: Promise<HighlighterCore> | null = null;

/** "src/app/base.py" -> "python"; "notes.xyz" -> null. */
export function languageOf(path: string): Language | null {
  const name = path.split("/").pop() ?? ""; // "base.py"
  const byName = BY_NAME[name];
  if (byName !== undefined) {
    return byName;
  }
  const extension = name.includes(".") ? (name.split(".").pop() ?? "") : "";
  return BY_EXTENSION[extension.toLowerCase()] ?? null;
}

/** A chat answer's ```lang -> a language id, or null when it is not one we ship. */
export function languageOfFence(fence: string): Language | null {
  const word = fence.toLowerCase(); // "python", "py", "ts"
  return ALIASES[word] ?? BY_EXTENSION[word] ?? null;
}

/** The tokens of `code`, or null while Shiki loads (and for plain text). */
export function useTokens(code: string, language: Language | null): TokenLines | null {
  const [done, setDone] = useState<{ key: string; lines: TokenLines } | null>(null);
  const key = `${language}\n${code}`;

  useEffect(() => {
    if (language === null) {
      return;
    }
    let current = true;
    void tokenize(code, language).then((lines) => {
      if (current) {
        setDone({ key, lines });
      }
    });
    // A newer code or language wins: an older answer that arrives late is dropped.
    return () => {
      current = false;
    };
  }, [code, language, key]);

  if (language === null || done === null || done.key !== key) {
    return null;
  }
  return done.lines;
}

/** Shiki's tokens for `code`, line by line. */
export async function tokenize(code: string, language: Language): Promise<TokenLines> {
  const shiki = await loadHighlighter();
  if (!shiki.getLoadedLanguages().includes(language)) {
    await shiki.loadLanguage(LANGUAGES[language]());
  }
  const lines = shiki.codeToTokensBase(code, { lang: language, theme: "syn" });
  return lines.map((line) =>
    line.map((token) => ({
      text: token.content,
      color: token.color,
      // Shiki's FontStyle flags: 1 = italic.
      italic: ((token.fontStyle ?? 0) & 1) === 1,
    })),
  );
}

// Shiki loads on first use, in its own chunk: the page shows plain code first and never waits for it.
function loadHighlighter(): Promise<HighlighterCore> {
  if (highlighter === null) {
    highlighter = startHighlighter();
  }
  return highlighter;
}

async function startHighlighter(): Promise<HighlighterCore> {
  const [{ createHighlighterCore }, { createJavaScriptRegexEngine }] =
    await Promise.all([
      import("shiki/core"),
      import("shiki/engine/javascript"),
    ]);
  return createHighlighterCore({
    themes: [SYN_THEME],
    langs: [],
    engine: createJavaScriptRegexEngine(),
  });
}
