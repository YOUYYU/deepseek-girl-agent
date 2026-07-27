import { describe, expect, it } from "vitest";
import { DEFAULT_VOLUME, parseStoredVolume } from "./settingsStorage";

describe("parseStoredVolume", () => {
  it("uses the audible default when no preference exists", () => {
    expect(parseStoredVolume(null)).toBe(DEFAULT_VOLUME);
    expect(parseStoredVolume("")).toBe(DEFAULT_VOLUME);
  });

  it("clamps stored values to the supported range", () => {
    expect(parseStoredVolume("0.75")).toBe(0.75);
    expect(parseStoredVolume("-2")).toBe(0);
    expect(parseStoredVolume("5")).toBe(1);
    expect(parseStoredVolume("invalid")).toBe(DEFAULT_VOLUME);
  });
});
