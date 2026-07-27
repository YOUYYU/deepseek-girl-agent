import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ContextPolicy } from "../types";
import { CONTEXT_PROFILES, ContextSettings } from "./ContextSettings";

describe("ContextSettings", () => {
  it("uses the V4-scaled long-memory profile", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn().mockResolvedValue(true);
    render(<ContextSettings policy={CONTEXT_PROFILES.auto} onSave={onSave} />);

    await user.click(screen.getByRole("button", { name: /长记忆/ }));
    await user.click(screen.getByRole("button", { name: "保存上下文策略" }));

    expect(onSave).toHaveBeenCalledWith(CONTEXT_PROFILES.long_memory);
    expect(CONTEXT_PROFILES.long_memory.summary_trigger_tokens).toBe(720_000);
    expect(CONTEXT_PROFILES.long_memory.keep_tool_calls).toBe(8);
  });

  it("shows the emergency trim notice when custom summarization is disabled", async () => {
    const user = userEvent.setup();
    const policy: ContextPolicy = { ...CONTEXT_PROFILES.auto, mode: "custom" };
    render(<ContextSettings policy={policy} onSave={vi.fn()} />);

    await user.click(screen.getByRole("checkbox", { name: "自动总结" }));

    expect(screen.getByText(/接近 800K/)).toBeTruthy();
  });
});
