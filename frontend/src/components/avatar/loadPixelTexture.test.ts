import { describe, expect, it } from "vitest";
import { clearPartialAlpha } from "./loadPixelTexture";

describe("clearPartialAlpha", () => {
  it("keeps binary alpha and removes semi-transparent edge pixels", () => {
    const pixels = new Uint8ClampedArray([
      10, 20, 30, 0, 40, 50, 60, 1, 70, 80, 90, 254, 100, 110, 120, 255,
    ]);

    clearPartialAlpha(pixels);

    expect([pixels[3], pixels[7], pixels[11], pixels[15]]).toEqual([
      0, 0, 0, 255,
    ]);
  });
});
