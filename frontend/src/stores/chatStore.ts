import { create } from "zustand";
import type { ChatHistoryResponse, ChatMessage, Conversation } from "../types";

const greetingMessages = (conversation?: Conversation): ChatMessage[] =>
  conversation?.greeting
    ? [
        {
          id: `greeting-${conversation.id}-${conversation.preset_revision}`,
          role: "assistant",
          content: conversation.greeting,
          status: "complete",
        },
      ]
    : [];

type ChatState = {
  conversations: Conversation[];
  activeConversationId: string | null;
  messages: ChatMessage[];
  historyCursor: number | null;
  hasMore: boolean;
  activeRequestId: string | null;
  isStreaming: boolean;
  setConversations: (conversations: Conversation[]) => void;
  addConversation: (conversation: Conversation) => void;
  updateConversation: (conversation: Conversation) => void;
  activateConversation: (conversationId: string) => void;
  removeConversation: (conversationId: string) => void;
  loadHistory: (page: ChatHistoryResponse) => void;
  prependHistory: (page: ChatHistoryResponse) => void;
  startRequest: (requestId: string, content: string) => void;
  addToken: (requestId: string, token: string) => void;
  finishRequest: (requestId: string) => void;
  failRequest: (requestId: string) => void;
  clearHistory: () => void;
  resetSession: () => void;
};

const historyMessages = (page: ChatHistoryResponse): ChatMessage[] =>
  page.messages.map((message) => ({
    id: message.id,
    role: message.role,
    content: message.content,
    status: "complete",
    sequence: message.sequence,
    createdAt: message.created_at,
  }));

export const useChatStore = create<ChatState>((set) => ({
  conversations: [],
  activeConversationId: null,
  messages: [],
  historyCursor: null,
  hasMore: false,
  activeRequestId: null,
  isStreaming: false,
  setConversations: (conversations) =>
    set((state) => ({
      conversations,
      activeConversationId:
        state.activeConversationId &&
        conversations.some((item) => item.id === state.activeConversationId)
          ? state.activeConversationId
          : (conversations[0]?.id ?? null),
    })),
  addConversation: (conversation) =>
    set((state) => ({
      conversations: [
        conversation,
        ...state.conversations.filter((item) => item.id !== conversation.id),
      ],
      activeConversationId: conversation.id,
      messages: greetingMessages(conversation),
      historyCursor: null,
      hasMore: false,
      activeRequestId: null,
      isStreaming: false,
    })),
  updateConversation: (conversation) =>
    set((state) => ({
      conversations: state.conversations.map((item) =>
        item.id === conversation.id ? conversation : item,
      ),
      messages:
        state.activeConversationId === conversation.id &&
        state.messages.every((message) => message.id.startsWith("greeting-"))
          ? greetingMessages(conversation)
          : state.messages,
    })),
  activateConversation: (conversationId) =>
    set((state) =>
      state.activeConversationId === conversationId
        ? state
        : {
            activeConversationId: conversationId,
            messages: greetingMessages(
              state.conversations.find((item) => item.id === conversationId),
            ),
            historyCursor: null,
            hasMore: false,
            activeRequestId: null,
            isStreaming: false,
          },
    ),
  removeConversation: (conversationId) =>
    set((state) => {
      const conversations = state.conversations.filter(
        (item) => item.id !== conversationId,
      );
      const removedActive = state.activeConversationId === conversationId;
      return {
        conversations,
        activeConversationId: removedActive
          ? (conversations[0]?.id ?? null)
          : state.activeConversationId,
        ...(removedActive
          ? {
              messages: greetingMessages(conversations[0]),
              historyCursor: null,
              hasMore: false,
              activeRequestId: null,
              isStreaming: false,
            }
          : {}),
      };
    }),
  loadHistory: (page) =>
    set((state) =>
      state.activeConversationId !== page.conversation_id
        ? state
        : {
            messages:
              page.messages.length > 0
                ? historyMessages(page)
                : greetingMessages(
                    state.conversations.find(
                      (item) => item.id === state.activeConversationId,
                    ),
                  ),
            historyCursor: page.next_cursor,
            hasMore: page.next_cursor !== null,
          },
    ),
  prependHistory: (page) =>
    set((state) => {
      const known = new Set(state.messages.map((message) => message.id));
      const older = historyMessages(page).filter(
        (message) => !known.has(message.id),
      );
      return {
        messages: [...older, ...state.messages],
        historyCursor: page.next_cursor,
        hasMore: page.next_cursor !== null,
      };
    }),
  startRequest: (requestId, content) =>
    set((state) => {
      const existingUser = state.messages.some(
        (message) => message.requestId === requestId && message.role === "user",
      );
      const withoutAssistant = state.messages.filter(
        (message) =>
          !(message.requestId === requestId && message.role === "assistant"),
      );
      const userMessage: ChatMessage = {
        id: `${requestId}-user`,
        requestId,
        role: "user",
        content,
        status: "complete",
      };
      const assistantMessage: ChatMessage = {
        id: `${requestId}-assistant`,
        requestId,
        role: "assistant",
        content: "",
        status: "streaming",
      };
      return {
        conversations: state.conversations.map((conversation) =>
          conversation.id === state.activeConversationId &&
          conversation.title === "新对话"
            ? {
                ...conversation,
                title: Array.from(content).slice(0, 80).join(""),
                updated_at: new Date().toISOString(),
              }
            : conversation,
        ),
        messages: [
          ...withoutAssistant,
          ...(existingUser ? [] : [userMessage]),
          assistantMessage,
        ],
        activeRequestId: requestId,
        isStreaming: true,
      };
    }),
  addToken: (requestId, token) =>
    set((state) => ({
      messages: state.messages.map((message) =>
        message.requestId === requestId && message.role === "assistant"
          ? { ...message, content: message.content + token }
          : message,
      ),
    })),
  finishRequest: (requestId) =>
    set((state) => ({
      messages: state.messages.map((message) =>
        message.requestId === requestId && message.role === "assistant"
          ? { ...message, status: "complete" }
          : message,
      ),
      activeRequestId:
        state.activeRequestId === requestId ? null : state.activeRequestId,
      isStreaming:
        state.activeRequestId === requestId ? false : state.isStreaming,
    })),
  failRequest: (requestId) =>
    set((state) => ({
      messages: state.messages.map((message) =>
        message.requestId === requestId && message.role === "assistant"
          ? { ...message, status: "error" }
          : message,
      ),
      activeRequestId:
        state.activeRequestId === requestId ? null : state.activeRequestId,
      isStreaming:
        state.activeRequestId === requestId ? false : state.isStreaming,
    })),
  clearHistory: () =>
    set((state) => ({
      conversations: state.conversations.map((conversation) => ({
        ...conversation,
        title: "新对话",
      })),
      messages: greetingMessages(
        state.conversations.find(
          (conversation) => conversation.id === state.activeConversationId,
        ),
      ),
      historyCursor: null,
      hasMore: false,
      activeRequestId: null,
      isStreaming: false,
    })),
  resetSession: () =>
    set({
      conversations: [],
      activeConversationId: null,
      messages: [],
      historyCursor: null,
      hasMore: false,
      activeRequestId: null,
      isStreaming: false,
    }),
}));
