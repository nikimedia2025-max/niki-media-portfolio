import { describe, expect, it } from "vitest";
import { countWords, estimateSeconds, formatBytes, formatDuration, previewSnippet } from "./utils";

describe("utils", () => {
  it("counts words", () => {
    expect(countWords("")).toBe(0);
    expect(countWords("  one two\nthree  ")).toBe(3);
  });
  it("estimates narration at 150 wpm and speed", () => {
    const text = Array(150).fill("word").join(" ");
    expect(estimateSeconds(text)).toBe(60);
    expect(estimateSeconds(text, 2)).toBe(30);
  });
  it("formats durations", () => {
    expect(formatDuration(0)).toBe("0:00");
    expect(formatDuration(75)).toBe("1:15");
    expect(formatDuration(3725)).toBe("1:02:05");
    expect(formatDuration(null)).toBe("—");
  });
  it("formats bytes", () => {
    expect(formatBytes(2048)).toBe("2.0 KB");
  });
  it("builds a preview from whole sentences", () => {
    const t = "First sentence. Second one here. " + "x ".repeat(300);
    expect(previewSnippet(t, 40)).toBe("First sentence. Second one here.");
    expect(previewSnippet("short", 40)).toBe("short");
  });
});
