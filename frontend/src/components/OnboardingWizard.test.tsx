import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { AccountSettings, PromptPreset } from "../types";
import { CONTEXT_PROFILES } from "./ContextSettings";
import { OnboardingWizard } from "./OnboardingWizard";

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

const preset: PromptPreset = {
  id: "preset-1",
  name: "默认 DS酱",
  character_name: "DS酱",
  main_prompt: "保持准确。回复中不要使用 Emoji。",
  personality: "聪明",
  scenario: "鲸语终端",
  example_dialogue: "{{user}}：你好\n{{char}}：你好。",
  greeting: "把问题交给我。",
  revision: 1,
  is_default: true,
  created_at: "2026-07-27T00:00:00Z",
  updated_at: "2026-07-27T00:00:00Z",
};

describe("OnboardingWizard", () => {
  it("walks through V4 context and exposes the editable default prompt", async () => {
    const user = userEvent.setup();
    const onFinish = vi.fn().mockResolvedValue(undefined);
    render(
      <OnboardingWizard
        account={account}
        contextPolicy={CONTEXT_PROFILES.auto}
        presets={[preset]}
        activeConversationId="conversation-1"
        loading={false}
        onSaveModel={vi.fn().mockResolvedValue(true)}
        onSaveContext={vi.fn().mockResolvedValue(true)}
        onPresetsChange={vi.fn()}
        onConversationUpdated={vi.fn()}
        onFinish={onFinish}
      />,
    );

    expect(screen.getByText("上下文 1,000,000")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "下一步" }));
    expect(screen.getByRole("button", { name: /自动 320K/ })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "下一步" }));

    const prompt = screen.getByRole("textbox", {
      name: /主提示词/,
    }) as HTMLTextAreaElement;
    expect(prompt.value).toBe("保持准确。回复中不要使用 Emoji。");
    expect(prompt.disabled).toBe(false);

    await user.click(screen.getByRole("button", { name: "进入鲸语终端" }));
    expect(onFinish).toHaveBeenCalledOnce();
  });
});
