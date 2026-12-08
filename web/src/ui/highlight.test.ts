// languageOf / languageOfFence: the file name or a chat fence picks the language; anything else stays plain.
import { describe, expect, it } from "vitest";
import { languageOf, languageOfFence } from "./highlight";

describe("languageOf", () => {
  it("picks by extension", () => {
    expect(languageOf("src/app/base.py")).toBe("python");
    expect(languageOf("web/src/App.tsx")).toBe("tsx");
    expect(languageOf("change-review.toml")).toBe("toml");
  });

  it("picks by whole name", () => {
    expect(languageOf(".env")).toBe("dotenv");
    expect(languageOf("pom.xml")).toBe("xml");
  });

  it("leaves unknown files plain", () => {
    expect(languageOf("notes.xyz")).toBeNull();
    expect(languageOf("justfile")).toBeNull();
  });
});

describe("languageOfFence", () => {
  it("knows names and short forms", () => {
    expect(languageOfFence("python")).toBe("python");
    expect(languageOfFence("py")).toBe("python");
    expect(languageOfFence("TS")).toBe("typescript");
    expect(languageOfFence("brainfuck")).toBeNull();
  });
});
