import { describe, expect, it } from "vitest";
import { hiddenFrom, isTyping, panelForKey, toggle } from "./panels";

const PRESS = { key: "[", ctrlKey: false, metaKey: false, altKey: false, isComposing: false };
const BODY = { tagName: "BODY", isContentEditable: false };

describe("panelForKey", () => {
  it("maps the three keys", () => {
    expect(panelForKey(PRESS, BODY)).toBe("files");
    expect(panelForKey({ ...PRESS, key: "]" }, BODY)).toBe("chat");
    expect(panelForKey({ ...PRESS, key: "\\" }, BODY)).toBe("both");
    expect(panelForKey({ ...PRESS, key: "a" }, BODY)).toBeNull();
  });

  it("ignores keys with a modifier", () => {
    expect(panelForKey({ ...PRESS, metaKey: true }, BODY)).toBeNull();
    expect(panelForKey({ ...PRESS, ctrlKey: true }, BODY)).toBeNull();
    expect(panelForKey({ ...PRESS, altKey: true }, BODY)).toBeNull();
  });

  it("ignores keys while you type", () => {
    expect(panelForKey(PRESS, { tagName: "TEXTAREA", isContentEditable: false })).toBeNull();
    expect(panelForKey(PRESS, { tagName: "INPUT", isContentEditable: false })).toBeNull();
    expect(panelForKey(PRESS, { tagName: "DIV", isContentEditable: true })).toBeNull();
  });
});

describe("isTyping", () => {
  it("is false with no focus or a button", () => {
    expect(isTyping(null)).toBe(false);
    expect(isTyping({ tagName: "BUTTON", isContentEditable: false })).toBe(false);
  });
});

describe("toggle", () => {
  it("flips one panel", () => {
    expect(toggle({ files: false, chat: false }, "files")).toEqual({ files: true, chat: false });
    expect(toggle({ files: true, chat: false }, "chat")).toEqual({ files: true, chat: true });
  });

  it("hides both, or shows both when both are hidden", () => {
    expect(toggle({ files: true, chat: false }, "both")).toEqual({ files: true, chat: true });
    expect(toggle({ files: true, chat: true }, "both")).toEqual({ files: false, chat: false });
  });
});

describe("hiddenFrom", () => {
  it("reads what was saved", () => {
    expect(hiddenFrom('{"files":true,"chat":false}')).toEqual({ files: true, chat: false });
  });

  it("shows both for nothing or junk", () => {
    expect(hiddenFrom(null)).toEqual({ files: false, chat: false });
    expect(hiddenFrom("not json")).toEqual({ files: false, chat: false });
    expect(hiddenFrom("[1]")).toEqual({ files: false, chat: false });
  });
});
