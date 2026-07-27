import { describe, expect, it } from "vitest";
import { resolveApiErrorMessage } from "./errorMessages";

describe("resolveApiErrorMessage", () => {
  it("localizes stable API error codes", () => {
    expect(
      resolveApiErrorMessage(
        "STREAM_INTERRUPTED",
        "The stream was interrupted.",
        "fallback",
      ),
    ).toBe("回复流意外中断，请使用同一请求重试。");
  });

  it("keeps an unknown server message and otherwise uses the fallback", () => {
    expect(
      resolveApiErrorMessage("NEW_CODE", "Specific detail", "fallback"),
    ).toBe("Specific detail");
    expect(resolveApiErrorMessage(undefined, undefined, "fallback")).toBe(
      "fallback",
    );
  });
});
