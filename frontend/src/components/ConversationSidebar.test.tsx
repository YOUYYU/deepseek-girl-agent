import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ConversationSidebar } from "./ConversationSidebar";

const conversation = {
  id: "conversation-1",
  title: "V4 知识",
  created_at: "2026-07-27T00:00:00Z",
  updated_at: "2026-07-27T00:00:00Z",
  preset_id: "preset-1",
  preset_name: "默认 DS酱",
  preset_revision: 1,
  character_name: "DS酱",
  greeting: "你好。",
  context_policy: {
    mode: "auto" as const,
    summary_enabled: true,
    summary_trigger_tokens: 320_000,
    summary_trigger_messages: 160,
    keep_recent_messages: 48,
    tool_cleanup_tokens: 240_000,
    keep_tool_calls: 5,
  },
};

describe("ConversationSidebar", () => {
  it("shows the current thread and loads earlier messages", async () => {
    const user = userEvent.setup();
    const onLoadOlder = vi.fn().mockResolvedValue(undefined);
    render(
      <ConversationSidebar
        conversations={[conversation]}
        activeConversationId={conversation.id}
        messages={[
          {
            id: "message-1",
            role: "user",
            content: "V4 的上下文有多长？",
            status: "complete",
          },
          {
            id: "message-2",
            role: "assistant",
            content: "它是 **海豚科** 成员。",
            status: "complete",
          },
        ]}
        hasMoreMessages
        loading={false}
        error=""
        disabled={false}
        settingsOpen={false}
        characterName="DS酱"
        onNew={vi.fn()}
        onSelect={vi.fn()}
        onDelete={vi.fn()}
        onLoadOlder={onLoadOlder}
        onSettings={vi.fn()}
      />,
    );

    expect(screen.getByRole("log", { name: "当前会话消息记录" })).toBeTruthy();
    expect(screen.getByText("海豚科").tagName).toBe("STRONG");

    await user.click(screen.getByRole("button", { name: "更早消息" }));
    expect(onLoadOlder).toHaveBeenCalledTimes(1);
  });
});
