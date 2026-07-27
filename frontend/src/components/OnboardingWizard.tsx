import {
  ArrowLeft,
  ArrowRight,
  Check,
  KeyRound,
  Settings2,
  Sparkles,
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

type OnboardingWizardProps = {
  account: AccountSettings;
  contextPolicy: ContextPolicy;
  presets: PromptPreset[];
  activeConversationId: string | null;
  loading: boolean;
  onSaveModel: (model: string, apiKey: string) => Promise<boolean>;
  onSaveContext: (policy: ContextPolicy) => Promise<boolean>;
  onPresetsChange: (presets: PromptPreset[]) => void;
  onConversationUpdated: (conversation: Conversation) => void;
  onFinish: () => Promise<void>;
};

const stepMeta = [
  { title: "连接模型", icon: KeyRound },
  { title: "上下文", icon: Settings2 },
  { title: "角色提示词", icon: Sparkles },
];

export function OnboardingWizard({
  account,
  contextPolicy,
  presets,
  activeConversationId,
  loading,
  onSaveModel,
  onSaveContext,
  onPresetsChange,
  onConversationUpdated,
  onFinish,
}: OnboardingWizardProps) {
  const [step, setStep] = useState(0);
  const [model, setModel] = useState(account.model);
  const [apiKey, setApiKey] = useState("");
  const [modelSaved, setModelSaved] = useState(account.api_key_configured);
  const [finishing, setFinishing] = useState(false);
  const panelRef = useRef<HTMLElement>(null);

  useEffect(() => {
    panelRef.current?.focus();
  }, []);

  const saveModel = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const saved = await onSaveModel(model, apiKey);
    if (saved) {
      setApiKey("");
      setModelSaved(true);
    }
  };

  const finish = async () => {
    setFinishing(true);
    try {
      await onFinish();
    } finally {
      setFinishing(false);
    }
  };

  const ActiveIcon = stepMeta[step].icon;
  return (
    <div className="modal-layer onboarding-layer" role="presentation">
      <section
        ref={panelRef}
        className="onboarding-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="onboarding-title"
        tabIndex={-1}
      >
        <header>
          <div>
            <span className="panel-index">FIRST CONTACT / {step + 1} OF 3</span>
            <h2 id="onboarding-title">{stepMeta[step].title}</h2>
          </div>
          <button
            type="button"
            className="square-button"
            aria-label="稍后再设置"
            title="稍后再设置"
            disabled={finishing}
            onClick={() => void finish()}
          >
            <X aria-hidden="true" />
          </button>
        </header>

        <div
          className="onboarding-progress"
          role="progressbar"
          aria-label={`第 ${step + 1} 步，共 3 步`}
          aria-valuemin={1}
          aria-valuemax={3}
          aria-valuenow={step + 1}
        >
          {stepMeta.map((item, index) => (
            <span key={item.title} className={index <= step ? "active" : ""} />
          ))}
        </div>

        <div className="onboarding-scroll">
          <div className="onboarding-heading">
            <ActiveIcon aria-hidden="true" />
            <p>
              {step === 0 &&
                "选择 DeepSeek V4 模型并保存自己的 API Key。没有 Key 也可以先浏览界面。"}
              {step === 1 &&
                "默认使用自动模式；三种模式和高级范围都按 V4 的 1M 上下文定标。"}
              {step === 2 &&
                "这是当前默认提示词，可直接修改或保持原样。默认提示词禁止使用 Emoji。"}
            </p>
          </div>

          {step === 0 && (
            <form className="onboarding-model" onSubmit={saveModel}>
              <label>
                模型
                <select
                  value={model}
                  onChange={(event) => setModel(event.target.value)}
                >
                  {account.models.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.label}
                    </option>
                  ))}
                </select>
              </label>
              <div className="model-spec-line">
                <span>上下文 1,000,000</span>
                <span>官方最大输出 384,000</span>
                <span>应用回答上限 32,768</span>
              </div>
              <label>
                DeepSeek API Key
                <input
                  type="text"
                  name="onboarding-deepseek-api-key"
                  className="secret-input"
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                  autoComplete="off"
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
              <button
                type="submit"
                className="action-button"
                disabled={
                  loading ||
                  !model ||
                  (!apiKey.trim() && !account.api_key_configured)
                }
              >
                {modelSaved ? (
                  <Check aria-hidden="true" />
                ) : (
                  <KeyRound aria-hidden="true" />
                )}
                {modelSaved ? "连接设置已保存" : "保存连接设置"}
              </button>
            </form>
          )}

          {step === 1 && (
            <ContextSettings
              compact
              policy={contextPolicy}
              loading={loading}
              onSave={onSaveContext}
            />
          )}

          {step === 2 && (
            <PresetManager
              compact
              applyOnSave
              presets={presets}
              activeConversationId={activeConversationId}
              loading={loading}
              onPresetsChange={onPresetsChange}
              onConversationUpdated={onConversationUpdated}
            />
          )}
        </div>

        <footer>
          <button
            type="button"
            className="line-button"
            disabled={step === 0 || finishing}
            onClick={() => setStep((current) => current - 1)}
          >
            <ArrowLeft aria-hidden="true" />
            上一步
          </button>
          {step < 2 ? (
            <button
              type="button"
              className="action-button"
              disabled={finishing}
              onClick={() => setStep((current) => current + 1)}
            >
              下一步
              <ArrowRight aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              className="action-button"
              disabled={finishing}
              onClick={() => void finish()}
            >
              <Check aria-hidden="true" />
              {finishing ? "正在完成" : "进入鲸语终端"}
            </button>
          )}
        </footer>
      </section>
    </div>
  );
}
