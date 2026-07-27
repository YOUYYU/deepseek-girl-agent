import { beforeEach, describe, expect, it } from "vitest";
import { useChatStore } from "./chatStore";

const contextPolicy = {
  mode: "auto" as const,
  summary_enabled: true,
  summary_trigger_tokens: 320_000,
  summary_trigger_messages: 160,
  keep_recent_messages: 48,
  tool_cleanup_tokens: 240_000,
  keep_tool_calls: 5,
};

const conversation = (id: string, title: string, greeting = "你好。") => ({
  id,
  title,
  created_at: "2026-07-27T00:00:00Z",
  updated_at: "2026-07-27T00:00:00Z",
  preset_id: "preset-1",
  preset_name: "默认 DS酱",
  preset_revision: 1,
  character_name: "DS酱",
  greeting,
  context_policy: contextPolicy,
});

describe("chatStore request lifecycle", () => {
  beforeEach(() => useChatStore.getState().resetSession());

  it("retries the same request without duplicating the user message", () => {
    const store = useChatStore.getState();
    store.startRequest("request-1", "第一次问题");
    store.addToken("request-1", "部分回答");
    useChatStore.getState().failRequest("request-1");

    useChatStore.getState().startRequest("request-1", "第一次问题");

    const messages = useChatStore
      .getState()
      .messages.filter((message) => message.requestId === "request-1");
    expect(messages).toHaveLength(2);
    expect(messages.filter((message) => message.role === "user")).toHaveLength(
      1,
    );
    expect(
      messages.find((message) => message.role === "assistant"),
    ).toMatchObject({
      content: "",
      status: "streaming",
    });
  });

  it("only lets the active request end the streaming state", () => {
    useChatStore.getState().startRequest("active", "问题");
    useChatStore.getState().finishRequest("stale");
    expect(useChatStore.getState().isStreaming).toBe(true);

    useChatStore.getState().addToken("active", "回答");
    useChatStore.getState().finishRequest("active");
    expect(useChatStore.getState().isStreaming).toBe(false);
    expect(
      useChatStore
        .getState()
        .messages.find((message) => message.id === "active-assistant"),
    ).toMatchObject({ content: "回答", status: "complete" });
  });

  it("switches conversations without mixing their messages", () => {
    const first = conversation("conversation-1", "第一段会话", "第一段开场白");
    const second = conversation("conversation-2", "第二段会话", "第二段开场白");
    useChatStore.getState().setConversations([first, second]);
    useChatStore.getState().startRequest("request-1", "第一段消息");

    useChatStore.getState().activateConversation(second.id);

    expect(useChatStore.getState().activeConversationId).toBe(second.id);
    expect(useChatStore.getState().messages).toHaveLength(1);
    expect(useChatStore.getState().messages[0].content).toBe("第二段开场白");
  });

  it("prepends older history without duplicating loaded messages", () => {
    useChatStore
      .getState()
      .setConversations([conversation("conversation-1", "历史")]);
    useChatStore.getState().loadHistory({
      conversation_id: "conversation-1",
      messages: [
        {
          id: "message-2",
          role: "assistant",
          content: "较新的回答",
          sequence: 2,
          created_at: "2026-07-27T00:02:00Z",
        },
      ],
      next_cursor: 2,
    });

    useChatStore.getState().prependHistory({
      conversation_id: "conversation-1",
      messages: [
        {
          id: "message-1",
          role: "user",
          content: "更早的问题",
          sequence: 1,
          created_at: "2026-07-27T00:01:00Z",
        },
        {
          id: "message-2",
          role: "assistant",
          content: "较新的回答",
          sequence: 2,
          created_at: "2026-07-27T00:02:00Z",
        },
      ],
      next_cursor: null,
    });

    expect(
      useChatStore.getState().messages.map((message) => message.id),
    ).toEqual(["message-1", "message-2"]);
    expect(useChatStore.getState().hasMore).toBe(false);
  });
});
