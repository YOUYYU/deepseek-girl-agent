import { Check, MessageSquarePlus, Settings, Trash2, X } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage, Conversation } from "../types";

type ConversationSidebarProps = {
  conversations: Conversation[];
  activeConversationId: string | null;
  messages: ChatMessage[];
  hasMoreMessages: boolean;
  loading: boolean;
  error: string;
  disabled: boolean;
  settingsOpen: boolean;
  characterName: string;
  onNew: () => void;
  onSelect: (conversationId: string) => void;
  onDelete: (conversationId: string) => void;
  onLoadOlder: () => Promise<void>;
  onSettings: () => void;
};

export function ConversationSidebar({
  conversations,
  activeConversationId,
  messages,
  hasMoreMessages,
  loading,
  error,
  disabled,
  settingsOpen,
  characterName,
  onNew,
  onSelect,
  onDelete,
  onLoadOlder,
  onSettings,
}: ConversationSidebarProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);
  const previousConversationRef = useRef<string | null>(null);
  const loadingOlderRef = useRef(false);
  const latestMessage = messages.at(-1);
  const latestMessageLength = latestMessage?.content.length ?? 0;

  useLayoutEffect(() => {
    void latestMessageLength;
    const transcript = transcriptRef.current;
    if (!transcript) return;

    const conversationChanged =
      previousConversationRef.current !== activeConversationId;
    previousConversationRef.current = activeConversationId;
    if (conversationChanged || latestMessage?.status === "streaming") {
      transcript.scrollTop = transcript.scrollHeight;
    }
  }, [activeConversationId, latestMessage?.status, latestMessageLength]);

  const loadOlderMessages = async () => {
    const transcript = transcriptRef.current;
    if (!transcript || !hasMoreMessages || loading || loadingOlderRef.current)
      return;

    loadingOlderRef.current = true;
    const previousHeight = transcript.scrollHeight;
    try {
      await onLoadOlder();
      window.requestAnimationFrame(() => {
        transcript.scrollTop += transcript.scrollHeight - previousHeight;
      });
    } finally {
      loadingOlderRef.current = false;
    }
  };

  return (
    <aside className="conversation-sidebar" aria-label="会话">
      <div className="sidebar-actions">
        <button
          type="button"
          className="new-conversation"
          disabled={disabled}
          onClick={onNew}
        >
          <MessageSquarePlus aria-hidden="true" />
          新会话
        </button>
        <button
          type="button"
          className="settings-command"
          disabled={disabled}
          onClick={onSettings}
          aria-haspopup="dialog"
          aria-expanded={settingsOpen}
        >
          <Settings aria-hidden="true" />
          设置
        </button>
      </div>

      <div className="conversation-heading">
        <span>CONVERSATIONS</span>
        <strong>会话记录</strong>
      </div>

      <div className="conversation-list" aria-busy={loading}>
        {error && <p className="conversation-error">{error}</p>}
        {conversations.map((conversation) => (
          <div
            className={
              conversation.id === activeConversationId
                ? "conversation-item active"
                : "conversation-item"
            }
            key={conversation.id}
          >
            {confirmDeleteId === conversation.id ? (
              <div className="conversation-confirm">
                <span>删除这个会话？</span>
                <button
                  type="button"
                  onClick={() => {
                    setConfirmDeleteId(null);
                    onDelete(conversation.id);
                  }}
                  aria-label={`确认删除 ${conversation.title}`}
                  title="确认删除"
                >
                  <Check aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDeleteId(null)}
                  aria-label="取消删除"
                  title="取消"
                >
                  <X aria-hidden="true" />
                </button>
              </div>
            ) : (
              <>
                <button
                  type="button"
                  className="conversation-select"
                  disabled={disabled}
                  onClick={() => onSelect(conversation.id)}
                  aria-current={
                    conversation.id === activeConversationId
                      ? "page"
                      : undefined
                  }
                  title={conversation.title}
                >
                  {conversation.title}
                </button>
                <button
                  type="button"
                  className="conversation-delete"
                  disabled={disabled}
                  onClick={() => setConfirmDeleteId(conversation.id)}
                  aria-label={`删除会话 ${conversation.title}`}
                  title="删除会话"
                >
                  <Trash2 aria-hidden="true" />
                </button>
              </>
            )}
          </div>
        ))}
        {loading && conversations.length === 0 && (
          <p className="conversation-empty">正在读取会话</p>
        )}
      </div>

      <div className="transcript-heading">
        <span>CURRENT THREAD</span>
        <strong>当前对话</strong>
      </div>
      <div
        ref={transcriptRef}
        className="conversation-transcript"
        onScroll={(event) => {
          if (event.currentTarget.scrollTop <= 24) {
            void loadOlderMessages();
          }
        }}
        aria-label="当前会话消息记录"
        aria-busy={loading}
        role="log"
      >
        {hasMoreMessages && (
          <button
            type="button"
            className="load-older-messages"
            disabled={loading}
            onClick={() => void loadOlderMessages()}
          >
            更早消息
          </button>
        )}
        {messages.map((message) => (
          <article
            className={`transcript-message ${message.role}`}
            key={message.id}
          >
            <span>{message.role === "user" ? "你" : characterName}</span>
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content || (message.status === "streaming" ? "..." : "")}
            </ReactMarkdown>
          </article>
        ))}
      </div>
    </aside>
  );
}
