import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AccountSettings } from "../types";
import { SettingsPanel } from "./SettingsPanel";

const account: AccountSettings = {
  api_key_configured: false,
  model: "deepseek-v4-flash",
  models: [
    {
      id: "deepseek-v4-flash",
      label: "DeepSeek V4 Flash",
      description: "Fast V4 model",
      context_window: 1_000_000,
      max_output_tokens: 384_000,
    },
  ],
};

const renderPanel = (
  onSave: (model: string, apiKey: string) => Promise<boolean>,
  onClose = vi.fn(),
) =>
  render(
    <SettingsPanel
      account={account}
      loading={false}
      message=""
      error=""
      muted={false}
      volume={0.45}
      reducedMotion={false}
      onClose={onClose}
      onReload={vi.fn()}
      onSave={onSave}
      onTest={vi.fn()}
      onClearKey={vi.fn()}
      onClearHistory={vi.fn()}
      onDeleteAccount={vi.fn()}
      onMutedChange={vi.fn()}
      onVolumeChange={vi.fn()}
      onReducedMotionChange={vi.fn()}
    />,
  );

describe("SettingsPanel", () => {
  beforeEach(() => {
    document.body.innerHTML = "";
  });

  it("keeps the API key out of browser password autofill", () => {
    renderPanel(vi.fn().mockResolvedValue(true));

    const apiKey = screen.getByLabelText(
      "DeepSeek API Key",
    ) as HTMLInputElement;

    expect(apiKey.type).toBe("text");
    expect(apiKey.name).toBe("deepseek-api-key");
    expect(apiKey.autocomplete).toBe("off");
    expect(apiKey.dataset.lpignore).toBe("true");
    expect(apiKey.dataset["1pIgnore"]).toBe("true");
  });

  it("keeps a newly entered API key when saving fails", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn().mockResolvedValue(false);
    renderPanel(onSave);

    const apiKey = screen.getByLabelText(
      "DeepSeek API Key",
    ) as HTMLInputElement;
    await user.type(apiKey, "sk-test-value");
    await user.click(screen.getByRole("button", { name: "保存" }));

    expect(onSave).toHaveBeenCalledWith("deepseek-v4-flash", "sk-test-value");
    expect(apiKey.value).toBe("sk-test-value");
  });

  it("clears the API key only after a successful save", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn().mockResolvedValue(true);
    renderPanel(onSave);

    const apiKey = screen.getByLabelText(
      "DeepSeek API Key",
    ) as HTMLInputElement;
    await user.type(apiKey, "sk-test-value");
    await user.click(screen.getByRole("button", { name: "保存" }));

    expect(apiKey.value).toBe("");
  });

  it("closes on Escape and restores the previous focus", async () => {
    const trigger = document.createElement("button");
    document.body.append(trigger);
    trigger.focus();
    const onClose = vi.fn();
    const user = userEvent.setup();
    const view = renderPanel(vi.fn().mockResolvedValue(true), onClose);

    expect(
      (document.activeElement as HTMLElement).getAttribute("aria-label"),
    ).toBe("关闭设置");
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledOnce();

    view.unmount();
    expect(document.activeElement).toBe(trigger);
  });
});
