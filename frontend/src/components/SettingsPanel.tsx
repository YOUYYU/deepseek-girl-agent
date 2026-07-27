import {
  Check,
  Database,
  KeyRound,
  LoaderCircle,
  Palette,
  ScrollText,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import type {
  AccountSettings,
  ContextPolicy,
  Conversation,
  PromptPreset,
} from "../types";
import { ContextSettings } from "./ContextSettings";
import { PresetManager } from "./PresetManager";

type SettingsTab = "model" | "context" | "presets" | "interface" | "data";

type SettingsPanelProps = {
  account: AccountSettings | null;
  contextPolicy?: ContextPolicy | null;
  presets?: PromptPreset[];
  activeConversationId?: string | null;
  loading: boolean;
  message: string;
  error: string;
  muted: boolean;
  volume: number;
  reducedMotion: boolean;
  onClose: () => void;
  onReload: () => void;
  onSave: (model: string, apiKey: string) => Promise<boolean>;
  onContextSave?: (policy: ContextPolicy) => Promise<boolean>;
  onPresetsChange?: (presets: PromptPreset[]) => void;
  onConversationUpdated?: (conversation: Conversation) => void;
  onRestartTutorial?: () => void;
  onTest: () => Promise<void>;
  onClearKey: () => Promise<void>;
  onClearHistory: () => Promise<void>;
  onDeleteAccount: (password: string) => Promise<void>;
  onMutedChange: (muted: boolean) => void;
  onVolumeChange: (volume: number) => void;
  onReducedMotionChange: (reduced: boolean) => void;
};

const tabs: Array<{ id: SettingsTab; label: string }> = [
  { id: "model", label: "模型" },
  { id: "context", label: "上下文" },
  { id: "presets", label: "角色预设" },
  { id: "interface", label: "界面" },
  { id: "data", label: "数据控制" },
];

export function SettingsPanel({
  account,
  contextPolicy = null,
  presets = [],
  activeConversationId = null,
  loading,
  message,
  error,
  muted,
  volume,
  reducedMotion,
  onClose,
  onReload,
  onSave,
  onContextSave = async () => false,
  onPresetsChange = () => undefined,
  onConversationUpdated = () => undefined,
  onRestartTutorial,
  onTest,
  onClearKey,
  onClearHistory,
  onDeleteAccount,
  onMutedChange,
  onVolumeChange,
  onReducedMotionChange,
}: SettingsPanelProps) {
  const [tab, setTab] = useState<SettingsTab>("model");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [password, setPassword] = useState("");
  const panelRef = useRef<HTMLElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const previousFocus =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    closeButtonRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== "Tab") return;
      const focusable = Array.from(
        panelRef.current?.querySelectorAll<HTMLElement>(
          'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ) ?? [],
      ).filter((element) => element.getClientRects().length > 0);
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      previousFocus?.focus();
    };
  }, []);

  useEffect(() => {
    if (account) setModel(account.model);
  }, [account]);

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const saved = await onSave(model, apiKey);
    if (saved) setApiKey("");
  };

  return (
    <div className="modal-layer" role="presentation">
      <section
        ref={panelRef}
        className="settings-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
        aria-busy={loading}
      >
        <header>
          <div>
            <span className="panel-index">SYSTEM / CONFIG</span>
            <h2 id="settings-title">频道设置</h2>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            className="square-button"
            onClick={onClose}
            aria-label="关闭设置"
            title="关闭"
          >
            <X aria-hidden="true" />
          </button>
        </header>

        <nav className="settings-tabs" aria-label="设置分类">
          {tabs.map((item) => (
            <button
              key={item.id}
              type="button"
              className={tab === item.id ? "active" : ""}
              aria-current={tab === item.id ? "page" : undefined}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        {!account ? (
          <div className="settings-loading">
            {loading ? (
              <>
                <LoaderCircle className="spin" aria-hidden="true" />
                正在读取设置
              </>
            ) : (
              <>
                <span>设置暂时不可用</span>
                <button
                  type="button"
                  className="line-button"
                  onClick={onReload}
                >
                  重新读取
                </button>
              </>
            )}
          </div>
        ) : (
          <div className="settings-scroll">
            {tab === "model" && (
              <form className="settings-block" onSubmit={save}>
                <div className="block-title">
                  <KeyRound aria-hidden="true" />
                  <div>
                    <h3>DeepSeek 连接</h3>
                    <p>Key 加密保存；模型请求与提示词发送至 DeepSeek。</p>
                  </div>
                </div>
                <label>
                  模型
                  <select
                    value={model}
                    onChange={(event) => setModel(event.target.value)}
                    required
                  >
                    {account.models.map((entry) => (
                      <option key={entry.id} value={entry.id}>
                        {entry.label} ·{" "}
                        {Math.round(entry.context_window / 1_000_000)}M 上下文
                      </option>
                    ))}
                  </select>
                </label>
                <p className="model-limit-note">
                  官方最大输出 384K；本应用单次回答上限 32,768 tokens。
                </p>
                <label>
                  DeepSeek API Key
                  <input
                    type="text"
                    name="deepseek-api-key"
                    className="secret-input"
                    value={apiKey}
                    onChange={(event) => setApiKey(event.target.value)}
                    autoComplete="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    data-1p-ignore="true"
                    data-lpignore="true"
                    placeholder={
                      account.api_key_configured
                        ? "已配置，输入新值可替换"
                        : "输入你的 API Key"
                    }
                  />
                </label>
                <div className="button-strip">
                  <button
                    type="submit"
                    className="action-button"
                    disabled={loading || !model}
                  >
                    保存
                  </button>
                  <button
                    type="button"
                    className="line-button"
                    disabled={loading || !account.api_key_configured}
                    onClick={() => void onTest()}
                  >
                    测试连接
                  </button>
                  <button
                    type="button"
                    className="line-button danger"
                    disabled={loading || !account.api_key_configured}
                    onClick={() => void onClearKey()}
                  >
                    清除 Key
                  </button>
                </div>
              </form>
            )}

            {tab === "context" && contextPolicy && (
              <div className="settings-block">
                <ContextSettings
                  policy={contextPolicy}
                  loading={loading}
                  onSave={onContextSave}
                />
              </div>
            )}

            {tab === "presets" && (
              <div className="settings-block">
                <div className="block-title">
                  <ScrollText aria-hidden="true" />
                  <div>
                    <h3>角色预设</h3>
                    <p>系统提示词完全由预设生成；默认提示词禁止使用 Emoji。</p>
                  </div>
                </div>
                <PresetManager
                  presets={presets}
                  activeConversationId={activeConversationId}
                  loading={loading}
                  onPresetsChange={onPresetsChange}
                  onConversationUpdated={onConversationUpdated}
                />
              </div>
            )}

            {tab === "interface" && (
              <section className="settings-block">
                <div className="block-title">
                  <Palette aria-hidden="true" />
                  <div>
                    <h3>界面</h3>
                    <p>这些偏好只保存在当前浏览器。</p>
                  </div>
                </div>
                <label className="toggle-row">
                  <input
                    type="checkbox"
                    checked={!muted}
                    onChange={(event) => onMutedChange(!event.target.checked)}
                  />
                  <span>
                    {muted ? (
                      <VolumeX aria-hidden="true" />
                    ) : (
                      <Volume2 aria-hidden="true" />
                    )}
                    文字音效
                  </span>
                </label>
                <label className="range-row">
                  音量
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={Math.round(volume * 100)}
                    onChange={(event) =>
                      onVolumeChange(Number(event.target.value) / 100)
                    }
                    disabled={muted}
                  />
                  <output>{Math.round(volume * 100)}%</output>
                </label>
                <label className="toggle-row">
                  <input
                    type="checkbox"
                    checked={reducedMotion}
                    onChange={(event) =>
                      onReducedMotionChange(event.target.checked)
                    }
                  />
                  <span>减少角色动态</span>
                </label>
                {onRestartTutorial && (
                  <button
                    type="button"
                    className="line-button"
                    onClick={onRestartTutorial}
                  >
                    重新打开新手教程
                  </button>
                )}
              </section>
            )}

            {tab === "data" && (
              <section className="settings-block danger-zone">
                <div className="block-title">
                  <Database aria-hidden="true" />
                  <div>
                    <h3>数据控制</h3>
                    <p>清除全部对话，或永久删除账号。</p>
                  </div>
                </div>
                <button
                  type="button"
                  className="line-button"
                  disabled={loading}
                  onClick={() => void onClearHistory()}
                >
                  <Trash2 aria-hidden="true" />
                  清除对话历史
                </button>
                <label>
                  删除账号确认密码
                  <input
                    type="password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    autoComplete="current-password"
                  />
                </label>
                <button
                  type="button"
                  className="delete-button"
                  disabled={loading || password.length < 8}
                  onClick={() => void onDeleteAccount(password)}
                >
                  永久删除账号
                </button>
              </section>
            )}
          </div>
        )}

        {(message || error) && (
          <div
            className={error ? "panel-status error" : "panel-status"}
            role={error ? "alert" : "status"}
            aria-live="polite"
          >
            {error ? <X aria-hidden="true" /> : <Check aria-hidden="true" />}
            <span>{error || message}</span>
          </div>
        )}
      </section>
    </div>
  );
}
