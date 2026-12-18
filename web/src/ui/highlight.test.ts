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

// A20.1 (M20): the languages of every test language, and the ones the playground repos use.
describe("languageOf, M20 languages", () => {
  it("picks each new language by extension or name", () => {
    expect(languageOf("src/Cart.cs")).toBe("csharp");
    expect(languageOf("src/lib.rs")).toBe("rust");
    expect(languageOf("lib/main.dart")).toBe("dart");
    expect(languageOf("tests/Cart.php")).toBe("php");
    expect(languageOf("Sources/App.swift")).toBe("swift");
    expect(languageOf("pkg/main.go")).toBe("go");
    expect(languageOf("build.gradle.kts")).toBe("kotlin");
    expect(languageOf("src/Build.kt")).toBe("kotlin");
    expect(languageOf("lib/git_url.rb")).toBe("ruby");
    expect(languageOf("Gemfile")).toBe("ruby");
  });

  it("knows the fences of the new languages", () => {
    expect(languageOfFence("rs")).toBe("rust");
    expect(languageOfFence("cs")).toBe("csharp");
    expect(languageOfFence("c#")).toBe("csharp");
    expect(languageOfFence("golang")).toBe("go");
    expect(languageOfFence("rb")).toBe("ruby");
  });
});
