import { BrainCircuit, Save } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { ContextMode, ContextPolicy } from "../types";

export const CONTEXT_PROFILES: Record<
  Exclude<ContextMode, "custom">,
  ContextPolicy
> = {
  cost_saver: {
    mode: "cost_saver",
    summary_enabled: true,
    summary_trigger_tokens: 128_000,
    summary_trigger_messages: 80,
    keep_recent_messages: 24,
    tool_cleanup_tokens: 96_000,
    keep_tool_calls: 3,
  },
  auto: {
    mode: "auto",
    summary_enabled: true,
    summary_trigger_tokens: 320_000,
    summary_trigger_messages: 160,
    keep_recent_messages: 48,
    tool_cleanup_tokens: 240_000,
    keep_tool_calls: 5,
  },
  long_memory: {
    mode: "long_memory",
    summary_enabled: true,
    summary_trigger_tokens: 720_000,
    summary_trigger_messages: 320,
    keep_recent_messages: 96,
    tool_cleanup_tokens: 512_000,
    keep_tool_calls: 8,
  },
};

const modeLabels: Array<{ mode: ContextMode; label: string; detail: string }> =
  [
    { mode: "cost_saver", label: "省费用", detail: "128K / 80 条" },
    { mode: "auto", label: "自动", detail: "320K / 160 条" },
    { mode: "long_memory", label: "长记忆", detail: "720K / 320 条" },
    { mode: "custom", label: "高级", detail: "自定义" },
  ];

type ContextSettingsProps = {
  policy: ContextPolicy;
  loading?: boolean;
  compact?: boolean;
  onSave: (policy: ContextPolicy) => Promise<boolean>;
};

type NumberFieldProps = {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  disabled?: boolean;
  onChange: (value: number) => void;
};

function NumberField({
  label,
  value,
  min,
  max,
  step,
  disabled,
  onChange,
}: NumberFieldProps) {
  const bounded = (next: number) => Math.min(max, Math.max(min, next));
  return (
    <label className="context-number-field">
      <span>{label}</span>
      <div>
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(Number(event.target.value))}
        />
        <input
          type="number"
          min={min}
          max={max}
          step={step}
          value={value}
          disabled={disabled}
          onChange={(event) => {
            const next = Number(event.target.value);
            if (Number.isFinite(next)) onChange(bounded(next));
          }}
        />
      </div>
    </label>
  );
}

export function ContextSettings({
  policy,
  loading = false,
  compact = false,
  onSave,
}: ContextSettingsProps) {
  const [draft, setDraft] = useState<ContextPolicy>(policy);
  const [status, setStatus] = useState("");

  useEffect(() => setDraft(policy), [policy]);

  const validation = useMemo(() => {
    if (draft.keep_recent_messages >= draft.summary_trigger_messages) {
      return "保留消息数必须小于摘要触发消息数。";
    }
    if (
      draft.summary_enabled &&
      draft.tool_cleanup_tokens >= draft.summary_trigger_tokens
    ) {
      return "工具清理阈值必须低于摘要阈值。";
    }
    return "";
  }, [draft]);

  const chooseMode = (mode: ContextMode) => {
    setStatus("");
    if (mode === "custom") {
      setDraft((current) => ({ ...current, mode: "custom" }));
      return;
    }
    setDraft(CONTEXT_PROFILES[mode]);
  };

  const updateNumber = (
    field: keyof Pick<
      ContextPolicy,
      | "summary_trigger_tokens"
      | "summary_trigger_messages"
      | "keep_recent_messages"
      | "tool_cleanup_tokens"
      | "keep_tool_calls"
    >,
    value: number,
  ) => setDraft((current) => ({ ...current, mode: "custom", [field]: value }));

  const save = async () => {
    setStatus("");
    if (validation) return;
    const saved = await onSave(draft);
    if (saved) setStatus("上下文策略已保存。新默认仅用于以后创建的会话。 ");
  };

  return (
    <section
      className={compact ? "context-settings compact" : "context-settings"}
    >
      <div className="block-title">
        <BrainCircuit aria-hidden="true" />
        <div>
          <h3>上下文策略</h3>
          <p>DeepSeek V4：1M 上下文；项目回答上限：32,768 tokens。</p>
        </div>
      </div>

      <fieldset className="context-modes">
        <legend className="visually-hidden">上下文模式</legend>
        {modeLabels.map((item) => (
          <button
            key={item.mode}
            type="button"
            className={draft.mode === item.mode ? "active" : ""}
            aria-pressed={draft.mode === item.mode}
            onClick={() => chooseMode(item.mode)}
            disabled={loading}
          >
            <strong>{item.label}</strong>
            <span>{item.detail}</span>
          </button>
        ))}
      </fieldset>

      {draft.mode === "custom" && (
        <div className="context-advanced">
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={draft.summary_enabled}
              onChange={(event) =>
                setDraft((current) => ({
                  ...current,
                  mode: "custom",
                  summary_enabled: event.target.checked,
                }))
              }
            />
            <span>自动总结</span>
          </label>
          {!draft.summary_enabled && (
            <p className="context-warning">
              总结已关闭；输入接近 800K 时会临时省略最早的完整对话轮次。
            </p>
          )}
          <NumberField
            label="摘要触发 tokens"
            value={draft.summary_trigger_tokens}
            min={32_000}
            max={850_000}
            step={8_000}
            disabled={!draft.summary_enabled}
            onChange={(value) => updateNumber("summary_trigger_tokens", value)}
          />
          <NumberField
            label="摘要触发消息"
            value={draft.summary_trigger_messages}
            min={40}
            max={500}
            step={10}
            disabled={!draft.summary_enabled}
            onChange={(value) =>
              updateNumber("summary_trigger_messages", value)
            }
          />
          <NumberField
            label="保留最近消息"
            value={draft.keep_recent_messages}
            min={12}
            max={160}
            step={4}
            disabled={!draft.summary_enabled}
            onChange={(value) => updateNumber("keep_recent_messages", value)}
          />
          <NumberField
            label="工具结果清理 tokens"
            value={draft.tool_cleanup_tokens}
            min={16_000}
            max={700_000}
            step={8_000}
            onChange={(value) => updateNumber("tool_cleanup_tokens", value)}
          />
          <NumberField
            label="保留工具调用"
            value={draft.keep_tool_calls}
            min={1}
            max={10}
            step={1}
            onChange={(value) => updateNumber("keep_tool_calls", value)}
          />
        </div>
      )}

      {(validation || status) && (
        <p
          className={
            validation ? "context-validation error" : "context-validation"
          }
        >
          {validation || status}
        </p>
      )}
      <button
        type="button"
        className="action-button context-save"
        disabled={loading || Boolean(validation)}
        onClick={() => void save()}
      >
        <Save aria-hidden="true" /> 保存上下文策略
      </button>
    </section>
  );
}
