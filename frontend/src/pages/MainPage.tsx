import { KeyRound, LogOut, RotateCcw, Send, Square } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { authorizedFetch, readApiError } from "../api";
import {
  AVATAR_RENDER_REVISION,
  AvatarCanvas,
  type AvatarHandle,
} from "../components/AvatarCanvas";
import { PIXEL_EXPRESSIONS } from "../components/avatar/PixelDsChan";
import { ConversationSidebar } from "../components/ConversationSidebar";
import { OnboardingWizard } from "../components/OnboardingWizard";
import { SettingsPanel } from "../components/SettingsPanel";
import { SpeechBubble } from "../components/SpeechBubble";
import { useChatStream } from "../hooks/useChatStream";
import { detectExpression } from "../hooks/useSentiment";
import { useTextBlip } from "../hooks/useTextBlip";
import { useTypewriter } from "../hooks/useTypewriter";
import { useAuthStore } from "../stores/authStore";
import { useChatStore } from "../stores/chatStore";
import { useSettingsStore } from "../stores/settingsStore";
import type {
  AccountSettings,
  ChatHistoryResponse,
  ContextPolicy,
  Conversation,
  ConversationListResponse,
  PromptPreset,
  PromptPresetListResponse,
} from "../types";

const starterPrompts = [
  "告诉我一个 DeepSeek V4 冷知识",
  "杭州现在天气怎么样？",
  "搜索今天的 AI 新闻",
];

const expressionPreview = import.meta.env.DEV
  ? (PIXEL_EXPRESSIONS.find(
      (expression) =>
        expression ===
        new URLSearchParams(window.location.search).get("expression"),
    ) ?? null)
  : null;

export function MainPage() {
  const avatarRef = useRef<AvatarHandle>(null);
  const mouthTimerRef = useRef<number | null>(null);
  const expressionTimerRef = useRef<number | null>(null);
  const expressionDebounceRef = useRef<number | null>(null);
  const historyControllerRef = useRef<AbortController | null>(null);
  const [draft, setDraft] = useState("");
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [settingsMessage, setSettingsMessage] = useState("");
  const [settingsError, setSettingsError] = useState("");
  const [contextPolicy, setContextPolicy] = useState<ContextPolicy | null>(
    null,
  );
  const [presets, setPresets] = useState<PromptPreset[]>([]);
  const [tutorialRequested, setTutorialRequested] = useState(false);
  const [peekAvatar, setPeekAvatar] = useState(false);
  const [sideBubble, setSideBubble] = useState(false);

  const user = useAuthStore((state) => state.user);
  const updateUser = useAuthStore((state) => state.updateUser);
  const clearSession = useAuthStore((state) => state.clearSession);
  const messages = useChatStore((state) => state.messages);
  const conversations = useChatStore((state) => state.conversations);
  const activeConversationId = useChatStore(
    (state) => state.activeConversationId,
  );
  const isStreaming = useChatStore((state) => state.isStreaming);
  const historyCursor = useChatStore((state) => state.historyCursor);
  const hasMoreHistory = useChatStore((state) => state.hasMore);
  const account = useSettingsStore((state) => state.account);
  const muted = useSettingsStore((state) => state.muted);
  const volume = useSettingsStore((state) => state.volume);
  const reducedMotion = useSettingsStore((state) => state.reducedMotion);
  const setAccount = useSettingsStore((state) => state.setAccount);
  const setMuted = useSettingsStore((state) => state.setMuted);
  const setVolume = useSettingsStore((state) => state.setVolume);
  const setReducedMotion = useSettingsStore((state) => state.setReducedMotion);
  const { unlock, play } = useTextBlip({ muted, volume });

  useEffect(() => {
    const query = window.matchMedia(
      "(max-width: 560px), (max-height: 520px) and (max-width: 900px)",
    );
    const tabletQuery = window.matchMedia("(max-width: 980px)");
    const update = () => {
      setPeekAvatar(query.matches);
      setSideBubble(tabletQuery.matches);
    };
    update();
    query.addEventListener("change", update);
    tabletQuery.addEventListener("change", update);
    return () => {
      query.removeEventListener("change", update);
      tabletQuery.removeEventListener("change", update);
    };
  }, []);

  const onCharacter = useCallback(
    (requestId: string, character: string) => {
      useChatStore.getState().addToken(requestId, character);
      play(character);
      const audible = !/^\s|[，。！？、；：,.!?;:…—-]$/u.test(character);
      avatarRef.current?.setMouthOpen(audible ? 0.78 : 0);
      if (mouthTimerRef.current !== null) {
        window.clearTimeout(mouthTimerRef.current);
      }
      mouthTimerRef.current = window.setTimeout(() => {
        avatarRef.current?.setMouthOpen(0);
      }, 82);
    },
    [play],
  );
  const typewriter = useTypewriter({ onCharacter });
  const {
    send,
    cancel,
    error: chatError,
    contextNotice,
    failedRequest,
  } = useChatStream(typewriter);

  const latestAssistant = [...messages]
    .reverse()
    .find((message) => message.role === "assistant");
  const bubbleExpanded =
    Array.from(latestAssistant?.content || "").length > 160;
  const activeConversation = conversations.find(
    (conversation) => conversation.id === activeConversationId,
  );
  const characterName = activeConversation?.character_name || "DS酱";

  const loadLatestHistory = useCallback(async (conversationId: string) => {
    historyControllerRef.current?.abort();
    const controller = new AbortController();
    historyControllerRef.current = controller;
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const response = await authorizedFetch(
        `/api/chat/history?conversation_id=${encodeURIComponent(conversationId)}`,
        { signal: controller.signal },
      );
      if (!response.ok) throw new Error(await readApiError(response));
      useChatStore
        .getState()
        .loadHistory((await response.json()) as ChatHistoryResponse);
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === "AbortError")) {
        setHistoryError(
          cause instanceof Error ? cause.message : "无法读取对话记录。",
        );
      }
    } finally {
      if (historyControllerRef.current === controller) {
        historyControllerRef.current = null;
        setHistoryLoading(false);
      }
    }
  }, []);

  const loadOlderHistory = useCallback(async () => {
    if (!activeConversationId || historyCursor === null || historyLoading)
      return;

    setHistoryLoading(true);
    setHistoryError("");
    try {
      const response = await authorizedFetch(
        `/api/chat/history?conversation_id=${encodeURIComponent(activeConversationId)}&before_sequence=${historyCursor}`,
      );
      if (!response.ok) throw new Error(await readApiError(response));
      useChatStore
        .getState()
        .prependHistory((await response.json()) as ChatHistoryResponse);
    } catch (cause) {
      setHistoryError(
        cause instanceof Error ? cause.message : "无法读取更早的对话记录。",
      );
    } finally {
      setHistoryLoading(false);
    }
  }, [activeConversationId, historyCursor, historyLoading]);

  const createConversation = useCallback(async (): Promise<Conversation> => {
    const response = await authorizedFetch("/api/chat/conversations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "新对话" }),
    });
    if (!response.ok) throw new Error(await readApiError(response));
    return (await response.json()) as Conversation;
  }, []);

  const loadConversations = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const response = await authorizedFetch("/api/chat/conversations");
      if (!response.ok) throw new Error(await readApiError(response));
      const payload = (await response.json()) as ConversationListResponse;
      let nextConversations = payload.conversations;
      if (nextConversations.length === 0) {
        nextConversations = [await createConversation()];
      }
      useChatStore.getState().setConversations(nextConversations);
      const activeId = useChatStore.getState().activeConversationId;
      if (activeId) await loadLatestHistory(activeId);
    } catch (cause) {
      setHistoryError(
        cause instanceof Error ? cause.message : "无法读取会话记录。",
      );
    } finally {
      setHistoryLoading(false);
    }
  }, [createConversation, loadLatestHistory]);

  useEffect(() => {
    void loadConversations();
    return () => historyControllerRef.current?.abort();
  }, [loadConversations]);

  useEffect(() => {
    if (expressionPreview) {
      avatarRef.current?.setExpression(expressionPreview);
      return;
    }
    const content = latestAssistant?.content;
    if (latestAssistant?.status === "streaming") {
      if (expressionDebounceRef.current !== null) {
        window.clearTimeout(expressionDebounceRef.current);
      }
      if (!content) {
        avatarRef.current?.setExpression("thinking");
      } else {
        expressionDebounceRef.current = window.setTimeout(() => {
          avatarRef.current?.setExpression(detectExpression(content));
        }, 500);
      }
      return;
    }

    if (!content) {
      avatarRef.current?.setExpression("neutral");
      return;
    }

    const detected = detectExpression(content);
    avatarRef.current?.setExpression(
      detected === "neutral" ? "success" : detected,
    );
    if (expressionTimerRef.current !== null) {
      window.clearTimeout(expressionTimerRef.current);
    }
    expressionTimerRef.current = window.setTimeout(() => {
      avatarRef.current?.setExpression("neutral");
    }, 3000);
  }, [latestAssistant?.content, latestAssistant?.status]);

  useEffect(
    () => () => {
      if (mouthTimerRef.current !== null) {
        window.clearTimeout(mouthTimerRef.current);
      }
      if (expressionTimerRef.current !== null) {
        window.clearTimeout(expressionTimerRef.current);
      }
      if (expressionDebounceRef.current !== null) {
        window.clearTimeout(expressionDebounceRef.current);
      }
    },
    [],
  );

  const loadSettings = useCallback(async () => {
    setSettingsLoading(true);
    setSettingsError("");
    try {
      const [settingsResponse, contextResponse, presetsResponse] =
        await Promise.all([
          authorizedFetch("/api/auth/me/settings"),
          authorizedFetch("/api/auth/me/context"),
          authorizedFetch("/api/presets"),
        ]);
      for (const response of [
        settingsResponse,
        contextResponse,
        presetsResponse,
      ]) {
        if (!response.ok) throw new Error(await readApiError(response));
      }
      const next = (await settingsResponse.json()) as AccountSettings;
      const nextContext = (await contextResponse.json()) as ContextPolicy;
      const nextPresets =
        (await presetsResponse.json()) as PromptPresetListResponse;
      setAccount(next);
      setContextPolicy(nextContext);
      setPresets(nextPresets.presets);
      const currentUser = useAuthStore.getState().user;
      if (currentUser) {
        updateUser({
          ...currentUser,
          model: next.model,
          api_key_configured: next.api_key_configured,
        });
      }
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法读取设置。",
      );
    } finally {
      setSettingsLoading(false);
    }
  }, [setAccount, updateUser]);

  const onboardingCompleted = user?.onboarding_completed;
  useEffect(() => {
    if (onboardingCompleted === false) void loadSettings();
  }, [loadSettings, onboardingCompleted]);

  const openSettings = () => {
    setSettingsOpen(true);
    setSettingsMessage("");
    setSettingsError("");
    void loadSettings();
  };

  const saveSettings = async (model: string, apiKey: string) => {
    setSettingsLoading(true);
    setSettingsMessage("");
    setSettingsError("");
    try {
      const payload: { model: string; api_key?: string } = { model };
      if (apiKey.trim()) payload.api_key = apiKey.trim();
      const response = await authorizedFetch("/api/auth/me/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error(await readApiError(response));
      const next = (await response.json()) as AccountSettings;
      setAccount(next);
      if (user) {
        updateUser({
          ...user,
          model: next.model,
          api_key_configured: next.api_key_configured,
        });
      }
      setSettingsMessage("设置已保存，Key 输入框已清空。");
      return true;
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法保存设置。",
      );
      return false;
    } finally {
      setSettingsLoading(false);
    }
  };

  const saveContextPolicy = async (policy: ContextPolicy) => {
    setSettingsLoading(true);
    setSettingsMessage("");
    setSettingsError("");
    try {
      const response = await authorizedFetch("/api/auth/me/context", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(policy),
      });
      if (!response.ok) throw new Error(await readApiError(response));
      const saved = (await response.json()) as ContextPolicy;
      setContextPolicy(saved);
      setSettingsMessage("账号默认上下文策略已保存；已有会话保持原快照。");
      return true;
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法保存上下文策略。",
      );
      return false;
    } finally {
      setSettingsLoading(false);
    }
  };

  const updateConversation = (conversation: Conversation) => {
    useChatStore.getState().updateConversation(conversation);
  };

  const completeOnboarding = async () => {
    setSettingsLoading(true);
    setSettingsError("");
    try {
      const response = await authorizedFetch("/api/auth/me/onboarding", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ completed: true }),
      });
      if (!response.ok) throw new Error(await readApiError(response));
      updateUser(await response.json());
      setTutorialRequested(false);
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法完成新手教程。",
      );
    } finally {
      setSettingsLoading(false);
    }
  };

  const testSettings = async () => {
    setSettingsLoading(true);
    setSettingsMessage("");
    setSettingsError("");
    try {
      const response = await authorizedFetch("/api/auth/me/settings/test", {
        method: "POST",
      });
      if (!response.ok) throw new Error(await readApiError(response));
      setSettingsMessage("连接成功，本次测试费用由你的 DeepSeek Key 承担。");
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "连接测试失败。",
      );
    } finally {
      setSettingsLoading(false);
    }
  };

  const clearApiKey = async () => {
    setSettingsLoading(true);
    setSettingsMessage("");
    setSettingsError("");
    try {
      const response = await authorizedFetch("/api/auth/me/settings/api-key", {
        method: "DELETE",
      });
      if (!response.ok) throw new Error(await readApiError(response));
      await loadSettings();
      setSettingsMessage("已删除服务端保存的 API Key。");
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法清除 API Key。",
      );
      setSettingsLoading(false);
    }
  };

  const clearHistory = async () => {
    setSettingsLoading(true);
    setSettingsMessage("");
    setSettingsError("");
    try {
      const response = await authorizedFetch("/api/auth/me/history", {
        method: "DELETE",
      });
      if (!response.ok) throw new Error(await readApiError(response));
      useChatStore.getState().clearHistory();
      setSettingsMessage("对话历史和记忆已经清除。");
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法清除对话历史。",
      );
    } finally {
      setSettingsLoading(false);
    }
  };

  const deleteAccount = async (password: string) => {
    setSettingsLoading(true);
    setSettingsMessage("");
    setSettingsError("");
    try {
      const response = await authorizedFetch("/api/auth/me", {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });
      if (!response.ok) throw new Error(await readApiError(response));
      useChatStore.getState().resetSession();
      setAccount(null);
      clearSession();
    } catch (cause) {
      setSettingsError(
        cause instanceof Error ? cause.message : "无法删除账号。",
      );
    } finally {
      setSettingsLoading(false);
    }
  };

  const selectConversation = (conversationId: string) => {
    if (
      isStreaming ||
      historyLoading ||
      conversationId === activeConversationId
    )
      return;
    useChatStore.getState().activateConversation(conversationId);
    void loadLatestHistory(conversationId);
  };

  const startNewConversation = async () => {
    if (isStreaming || historyLoading) return;
    setHistoryLoading(true);
    setHistoryError("");
    try {
      useChatStore.getState().addConversation(await createConversation());
    } catch (cause) {
      setHistoryError(
        cause instanceof Error ? cause.message : "无法创建新会话。",
      );
    } finally {
      setHistoryLoading(false);
    }
  };

  const deleteConversation = async (conversationId: string) => {
    if (isStreaming || historyLoading) return;
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const response = await authorizedFetch(
        `/api/chat/conversations/${encodeURIComponent(conversationId)}`,
        { method: "DELETE" },
      );
      if (!response.ok) throw new Error(await readApiError(response));
      useChatStore.getState().removeConversation(conversationId);
      let nextId = useChatStore.getState().activeConversationId;
      if (!nextId) {
        const replacement = await createConversation();
        useChatStore.getState().addConversation(replacement);
        nextId = replacement.id;
      }
      await loadLatestHistory(nextId);
    } catch (cause) {
      setHistoryError(
        cause instanceof Error ? cause.message : "无法删除会话。",
      );
    } finally {
      setHistoryLoading(false);
    }
  };

  const submit = async () => {
    const normalized = draft.trim();
    if (!normalized || isStreaming) return;
    await unlock();
    if (!user?.api_key_configured) {
      openSettings();
      setSettingsError("先配置 DeepSeek API Key 才能开始对话。");
      return;
    }
    setDraft("");
    void send(normalized).then((completed) => {
      if (completed) void loadConversations();
    });
  };

  const logout = async () => {
    try {
      await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "include",
      });
    } finally {
      useChatStore.getState().resetSession();
      setAccount(null);
      clearSession();
    }
  };

  return (
    <main className="game-screen">
      <div className="scene-block scene-block-one" aria-hidden="true" />
      <div className="scene-block scene-block-two" aria-hidden="true" />
      <header className="game-topbar">
        <div className="game-brand">
          <span>WHALE SIGNAL</span>
          <strong>鲸语终端</strong>
        </div>
        <div className="top-actions">
          <span className="connection-state">
            <i aria-hidden="true" /> {user?.username}
          </span>
          <button
            type="button"
            className="square-button"
            onClick={() => void logout()}
            aria-label="退出登录"
            title="退出登录"
          >
            <LogOut aria-hidden="true" />
          </button>
        </div>
      </header>

      <ConversationSidebar
        conversations={conversations}
        activeConversationId={activeConversationId}
        messages={messages}
        hasMoreMessages={hasMoreHistory}
        loading={historyLoading}
        error={historyError}
        disabled={isStreaming || historyLoading}
        settingsOpen={settingsOpen}
        characterName={characterName}
        onNew={() => void startNewConversation()}
        onSelect={selectConversation}
        onDelete={(conversationId) => void deleteConversation(conversationId)}
        onLoadOlder={loadOlderHistory}
        onSettings={openSettings}
      />

      <div className={peekAvatar ? "dialogue-stage peek" : "dialogue-stage"}>
        <section className="character-scene">
          <AvatarCanvas
            key={AVATAR_RENDER_REVISION}
            ref={avatarRef}
            reducedMotion={reducedMotion}
            presentation={peekAvatar ? "peek-left" : "full"}
          />
          <div className="character-id">
            <span>UNIT 01 / DEEPSEEK V4 ASSISTANT</span>
            <strong>{characterName}</strong>
          </div>
        </section>

        <div
          className={
            bubbleExpanded ? "bubble-position long" : "bubble-position"
          }
        >
          <SpeechBubble
            text={latestAssistant?.content || ""}
            thinking={isStreaming}
            expanded={bubbleExpanded}
            pointerDirection={
              peekAvatar || sideBubble
                ? peekAvatar
                  ? "top-left"
                  : "left"
                : bubbleExpanded
                  ? "left"
                  : "bottom-left"
            }
          />
        </div>
      </div>

      <section className="composer-hud">
        <div className="channel-status">
          <button
            type="button"
            className={`model-switch ${
              user?.api_key_configured ? "key-ready" : "key-missing"
            }`}
            onClick={openSettings}
            aria-label={`切换模型，当前${
              user?.api_key_configured ? user.model : "未配置模型 Key"
            }`}
            title="切换模型"
          >
            <KeyRound aria-hidden="true" />
            <span>
              {user?.api_key_configured ? user.model : "未配置模型 Key"}
            </span>
          </button>
          <span>{isStreaming ? "RECEIVING" : "READY"}</span>
        </div>
        <div className="starter-row">
          {starterPrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={isStreaming}
              onClick={() => setDraft(prompt)}
            >
              {prompt}
            </button>
          ))}
        </div>
        <div className="composer-input">
          <textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submit();
              }
            }}
            placeholder="输入消息"
            aria-label="消息"
            rows={2}
            disabled={isStreaming}
          />
          {isStreaming ? (
            <button
              type="button"
              className="send-command stop"
              onClick={cancel}
              aria-label="停止回复"
              title="停止"
            >
              <Square aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              className="send-command"
              onClick={() => void submit()}
              disabled={!draft.trim()}
              aria-label="发送消息"
              title="发送"
            >
              <Send aria-hidden="true" />
            </button>
          )}
        </div>
        {(chatError || failedRequest) && (
          <div className="chat-alert" role="alert">
            <span>{chatError}</span>
            {failedRequest && !isStreaming && (
              <button
                type="button"
                onClick={() => {
                  void unlock();
                  void send(
                    failedRequest.message,
                    failedRequest.requestId,
                    failedRequest.conversationId,
                  );
                }}
              >
                <RotateCcw aria-hidden="true" /> 使用同一请求重试
              </button>
            )}
          </div>
        )}
        {contextNotice && !chatError && (
          <div className="chat-alert context-notice" role="status">
            <span>{contextNotice}</span>
          </div>
        )}
      </section>

      <p className="fiction-notice">
        BYOK 模式。提示词与模型请求会发送至所选模型服务。
      </p>

      {settingsOpen && (
        <SettingsPanel
          account={account}
          contextPolicy={contextPolicy}
          presets={presets}
          activeConversationId={activeConversationId}
          loading={settingsLoading}
          message={settingsMessage}
          error={settingsError}
          muted={muted}
          volume={volume}
          reducedMotion={reducedMotion}
          onClose={() => setSettingsOpen(false)}
          onReload={() => void loadSettings()}
          onSave={saveSettings}
          onContextSave={saveContextPolicy}
          onPresetsChange={setPresets}
          onConversationUpdated={updateConversation}
          onRestartTutorial={() => {
            setSettingsOpen(false);
            setTutorialRequested(true);
          }}
          onTest={testSettings}
          onClearKey={clearApiKey}
          onClearHistory={clearHistory}
          onDeleteAccount={deleteAccount}
          onMutedChange={setMuted}
          onVolumeChange={setVolume}
          onReducedMotionChange={setReducedMotion}
        />
      )}

      {(tutorialRequested || user?.onboarding_completed === false) &&
        account &&
        contextPolicy &&
        presets.length > 0 && (
          <OnboardingWizard
            account={account}
            contextPolicy={contextPolicy}
            presets={presets}
            activeConversationId={activeConversationId}
            loading={settingsLoading}
            onSaveModel={saveSettings}
            onSaveContext={saveContextPolicy}
            onPresetsChange={setPresets}
            onConversationUpdated={updateConversation}
            onFinish={completeOnboarding}
          />
        )}
    </main>
  );
}
