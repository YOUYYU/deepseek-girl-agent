import {
  Copy,
  Download,
  FilePlus2,
  Save,
  Star,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { authorizedFetch, readApiError } from "../api";
import type {
  Conversation,
  PromptPreset,
  PromptPresetInput,
  PromptPresetListResponse,
} from "../types";

const emptyPreset = (): PromptPresetInput => ({
  name: "新角色预设",
  character_name: "DS酱",
  main_prompt: "",
  personality: "",
  scenario: "",
  example_dialogue: "",
  greeting: "",
});

const inputFromPreset = (preset: PromptPreset): PromptPresetInput => ({
  name: preset.name,
  character_name: preset.character_name,
  main_prompt: preset.main_prompt,
  personality: preset.personality,
  scenario: preset.scenario,
  example_dialogue: preset.example_dialogue,
  greeting: preset.greeting,
});

type PresetManagerProps = {
  presets: PromptPreset[];
  activeConversationId: string | null;
  loading?: boolean;
  compact?: boolean;
  applyOnSave?: boolean;
  onPresetsChange: (presets: PromptPreset[]) => void;
  onConversationUpdated: (conversation: Conversation) => void;
};

export function PresetManager({
  presets,
  activeConversationId,
  loading = false,
  compact = false,
  applyOnSave = false,
  onPresetsChange,
  onConversationUpdated,
}: PresetManagerProps) {
  const [selectedId, setSelectedId] = useState("");
  const [draft, setDraft] = useState<PromptPresetInput>(emptyPreset);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const importRef = useRef<HTMLInputElement>(null);

  const selected = presets.find((preset) => preset.id === selectedId);

  useEffect(() => {
    if (creating) return;
    const next =
      presets.find((preset) => preset.id === selectedId) ??
      presets.find((preset) => preset.is_default) ??
      presets[0];
    if (!next) return;
    setSelectedId(next.id);
    setDraft(inputFromPreset(next));
  }, [creating, presets, selectedId]);

  const choose = (id: string) => {
    const next = presets.find((preset) => preset.id === id);
    if (!next) return;
    setCreating(false);
    setSelectedId(id);
    setDraft(inputFromPreset(next));
    setStatus("");
    setError("");
  };

  const refresh = async (preferredId?: string) => {
    const response = await authorizedFetch("/api/presets");
    if (!response.ok) throw new Error(await readApiError(response));
    const next = (await response.json()) as PromptPresetListResponse;
    onPresetsChange(next.presets);
    if (preferredId) setSelectedId(preferredId);
  };

  const save = async () => {
    setBusy(true);
    setStatus("");
    setError("");
    try {
      const response = await authorizedFetch(
        creating ? "/api/presets" : `/api/presets/${selectedId}`,
        {
          method: creating ? "POST" : "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(draft),
        },
      );
      if (!response.ok) throw new Error(await readApiError(response));
      const saved = (await response.json()) as PromptPreset;
      setCreating(false);
      await refresh(saved.id);
      if (applyOnSave && activeConversationId) {
        const appliedResponse = await authorizedFetch(
          `/api/chat/conversations/${activeConversationId}/preset`,
          {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ preset_id: saved.id }),
          },
        );
        if (!appliedResponse.ok)
          throw new Error(await readApiError(appliedResponse));
        onConversationUpdated((await appliedResponse.json()) as Conversation);
        setStatus("预设已保存并应用到当前会话。 ");
      } else {
        setStatus("预设已保存。已有会话仍保留原快照，除非主动应用。 ");
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "无法保存预设。");
    } finally {
      setBusy(false);
    }
  };

  const runPresetAction = async (
    path: string,
    method: "POST" | "PUT" | "DELETE",
    success: string,
  ) => {
    setBusy(true);
    setStatus("");
    setError("");
    try {
      const response = await authorizedFetch(path, { method });
      if (!response.ok) throw new Error(await readApiError(response));
      const changed =
        response.status === 204
          ? null
          : ((await response.json()) as PromptPreset);
      await refresh(changed?.id);
      setStatus(success);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "预设操作失败。");
    } finally {
      setBusy(false);
    }
  };

  const applyToConversation = async () => {
    if (!selected || !activeConversationId) return;
    setBusy(true);
    setStatus("");
    setError("");
    try {
      const response = await authorizedFetch(
        `/api/chat/conversations/${activeConversationId}/preset`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preset_id: selected.id }),
        },
      );
      if (!response.ok) throw new Error(await readApiError(response));
      onConversationUpdated((await response.json()) as Conversation);
      setStatus("已应用到当前会话，消息历史保留，记忆快照将重建。 ");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "无法应用预设。");
    } finally {
      setBusy(false);
    }
  };

  const importPreset = async (file: File) => {
    setBusy(true);
    setStatus("");
    setError("");
    try {
      if (file.size > 65_536) throw new Error("预设文件不能超过 64 KiB。");
      const payload = JSON.parse(await file.text()) as unknown;
      const response = await authorizedFetch("/api/presets/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error(await readApiError(response));
      const imported = (await response.json()) as PromptPreset;
      await refresh(imported.id);
      setStatus("预设已导入。 ");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "无法导入预设。");
    } finally {
      setBusy(false);
      if (importRef.current) importRef.current.value = "";
    }
  };

  const exportPreset = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      const response = await authorizedFetch(
        `/api/presets/${selected.id}/export`,
      );
      if (!response.ok) throw new Error(await readApiError(response));
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `whale-preset-${selected.id}.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      setStatus("预设已导出。 ");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "无法导出预设。");
    } finally {
      setBusy(false);
    }
  };

  const disabled = loading || busy;
  const update = (field: keyof PromptPresetInput, value: string) =>
    setDraft((current) => ({ ...current, [field]: value }));

  return (
    <section className={compact ? "preset-manager compact" : "preset-manager"}>
      {!compact && (
        <div className="preset-toolbar">
          <label>
            预设
            <select
              value={creating ? "__new__" : selectedId}
              onChange={(event) => choose(event.target.value)}
              disabled={disabled || presets.length === 0}
            >
              {creating && <option value="__new__">新角色预设</option>}
              {presets.map((preset) => (
                <option key={preset.id} value={preset.id}>
                  {preset.name}
                  {preset.is_default ? "（默认）" : ""}
                </option>
              ))}
            </select>
          </label>
          <div className="preset-icon-actions">
            <button
              type="button"
              title="新建预设"
              aria-label="新建预设"
              disabled={disabled || presets.length >= 30}
              onClick={() => {
                setCreating(true);
                setSelectedId("");
                setDraft(
                  selected
                    ? {
                        ...inputFromPreset(selected),
                        name: `${selected.name} 副本`,
                      }
                    : emptyPreset(),
                );
              }}
            >
              <FilePlus2 aria-hidden="true" />
            </button>
            <button
              type="button"
              title="复制预设"
              aria-label="复制预设"
              disabled={disabled || !selected}
              onClick={() =>
                selected &&
                void runPresetAction(
                  `/api/presets/${selected.id}/duplicate`,
                  "POST",
                  "预设副本已创建。",
                )
              }
            >
              <Copy aria-hidden="true" />
            </button>
            <button
              type="button"
              title="设为默认"
              aria-label="设为默认"
              disabled={disabled || !selected || selected.is_default}
              onClick={() =>
                selected &&
                void runPresetAction(
                  `/api/presets/${selected.id}/default`,
                  "PUT",
                  "已设为新会话的默认预设。",
                )
              }
            >
              <Star aria-hidden="true" />
            </button>
            <button
              type="button"
              title="导入预设"
              aria-label="导入预设"
              disabled={disabled}
              onClick={() => importRef.current?.click()}
            >
              <Upload aria-hidden="true" />
            </button>
            <button
              type="button"
              title="导出预设"
              aria-label="导出预设"
              disabled={disabled || !selected}
              onClick={() => void exportPreset()}
            >
              <Download aria-hidden="true" />
            </button>
            <button
              type="button"
              title="删除预设"
              aria-label="删除预设"
              disabled={
                disabled ||
                !selected ||
                selected.is_default ||
                presets.length <= 1
              }
              onClick={() =>
                selected &&
                window.confirm(`删除预设“${selected.name}”？`) &&
                void runPresetAction(
                  `/api/presets/${selected.id}`,
                  "DELETE",
                  "预设已删除。",
                )
              }
            >
              <Trash2 aria-hidden="true" />
            </button>
          </div>
          <input
            ref={importRef}
            className="visually-hidden"
            type="file"
            accept="application/json,.json"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void importPreset(file);
            }}
          />
        </div>
      )}

      <div className="preset-fields">
        <label>
          预设名称
          <input
            value={draft.name}
            maxLength={80}
            disabled={disabled}
            onChange={(event) => update("name", event.target.value)}
          />
        </label>
        <label>
          角色名
          <input
            value={draft.character_name}
            maxLength={40}
            disabled={disabled}
            onChange={(event) => update("character_name", event.target.value)}
          />
        </label>
        <label className="preset-wide">
          主提示词
          <textarea
            value={draft.main_prompt}
            maxLength={24_000}
            rows={compact ? 10 : 12}
            disabled={disabled}
            onChange={(event) => update("main_prompt", event.target.value)}
          />
          <small>{draft.main_prompt.length.toLocaleString()} / 24,000</small>
        </label>
        <label>
          性格
          <textarea
            value={draft.personality}
            maxLength={8_000}
            rows={4}
            disabled={disabled}
            onChange={(event) => update("personality", event.target.value)}
          />
        </label>
        <label>
          场景
          <textarea
            value={draft.scenario}
            maxLength={8_000}
            rows={4}
            disabled={disabled}
            onChange={(event) => update("scenario", event.target.value)}
          />
        </label>
        <label>
          示例对话
          <textarea
            value={draft.example_dialogue}
            maxLength={12_000}
            rows={5}
            disabled={disabled}
            onChange={(event) => update("example_dialogue", event.target.value)}
          />
        </label>
        <label>
          开场白
          <textarea
            value={draft.greeting}
            maxLength={4_000}
            rows={5}
            disabled={disabled}
            onChange={(event) => update("greeting", event.target.value)}
          />
        </label>
      </div>

      {(error || status) && (
        <p
          className={error ? "preset-status error" : "preset-status"}
          role={error ? "alert" : "status"}
        >
          {error || status}
        </p>
      )}
      <div className="button-strip preset-actions">
        <button
          type="button"
          className="action-button"
          disabled={
            disabled ||
            !draft.name.trim() ||
            !draft.character_name.trim() ||
            !draft.main_prompt.trim()
          }
          onClick={() => void save()}
        >
          <Save aria-hidden="true" /> 保存预设
        </button>
        {!compact && (
          <button
            type="button"
            className="line-button"
            disabled={
              disabled || !selected || !activeConversationId || creating
            }
            onClick={() => void applyToConversation()}
          >
            应用到当前会话
          </button>
        )}
      </div>
    </section>
  );
}
