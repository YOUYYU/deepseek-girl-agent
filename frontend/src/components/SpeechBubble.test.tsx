import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SpeechBubble } from "./SpeechBubble";

describe("SpeechBubble", () => {
  it("announces thinking before the first streamed character", () => {
    render(<SpeechBubble text="" thinking />);

    const liveText = screen.getByText("正在整理线索", { exact: false });
    const liveRegion = liveText.closest("[aria-live]");
    expect(liveRegion?.getAttribute("aria-live")).toBe("polite");
    expect(liveRegion?.textContent).toContain("...");
  });

  it("renders safe markdown without interpreting raw HTML", () => {
    render(<SpeechBubble text={'<img src=x onerror="alert(1)">'} />);

    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText('<img src=x onerror="alert(1)">').textContent).toBe(
      '<img src=x onerror="alert(1)">',
    );
  });

  it("turns markdown emphasis into readable formatting", () => {
    render(<SpeechBubble text="这是 **重点内容**。" />);

    expect(screen.getByText("重点内容").tagName).toBe("STRONG");
  });

  it("marks long-copy geometry for the side-pointing bubble", () => {
    render(<SpeechBubble text="long reply" expanded />);

    expect(
      document
        .querySelector(".comic-bubble.expanded")
        ?.getAttribute("data-pointer-direction"),
    ).toBe("left");
  });

  it("supports the top-left pointer used by the mobile peek layout", () => {
    render(<SpeechBubble text="mobile" pointerDirection="top-left" />);

    expect(
      document
        .querySelector(".comic-bubble")
        ?.getAttribute("data-pointer-direction"),
    ).toBe("top-left");
  });

  it("keeps streamed long copy pinned to the newest text", async () => {
    const { rerender } = render(
      <SpeechBubble text="first chunk" thinking expanded />,
    );
    const copy = document.querySelector<HTMLElement>(".bubble-copy");
    expect(copy).not.toBeNull();
    if (!copy) return;

    Object.defineProperty(copy, "scrollHeight", {
      configurable: true,
      value: 420,
    });
    copy.scrollTop = 0;

    rerender(
      <SpeechBubble
        text="first chunk followed by a longer streamed chunk"
        thinking
        expanded
      />,
    );

    await waitFor(() => expect(copy.scrollTop).toBe(420));
  });
});
