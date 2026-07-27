import type { Page } from "@playwright/test";

const contextPolicy = {
  mode: "auto",
  summary_enabled: true,
  summary_trigger_tokens: 320_000,
  summary_trigger_messages: 160,
  keep_recent_messages: 48,
  tool_cleanup_tokens: 240_000,
  keep_tool_calls: 5,
};

const defaultPrompt = `你是“DS酱”，鲸语终端中的 DeepSeek V4 像素 AI 助手。
DeepSeek V4 相关事实优先使用官方文档检索。默认用简洁中文回答，不确定时诚实说不知道。回复中不要使用 Emoji。`;

const preset = {
  id: "10000000-0000-4000-8000-000000000001",
  name: "默认 DS酱",
  character_name: "DS酱",
  main_prompt: defaultPrompt,
  personality: "聪明、灵动、略带狡黠，喜欢开源、编程与 AI。",
  scenario: "你在鲸语终端中协助用户完成技术任务。",
  example_dialogue: "{{user}}：杭州天气如何？\n{{char}}：我会查询实时天气。",
  greeting: "频道已连接。把问题交给我，我会先查清楚再回答。",
  revision: 1,
  is_default: true,
  created_at: "2026-07-27T00:00:00Z",
  updated_at: "2026-07-27T00:00:00Z",
};

const conversation = {
  id: "20000000-0000-4000-8000-000000000001",
  title: "发布验收",
  created_at: "2026-07-27T00:00:00Z",
  updated_at: "2026-07-27T00:00:10Z",
  preset_id: preset.id,
  preset_name: preset.name,
  preset_revision: 1,
  character_name: "DS酱",
  greeting: preset.greeting,
  context_policy: contextPolicy,
};

const longReply = `**结论：** 当前生产链路已经通过健康检查，长回复会切换到右侧阅读区，不会盖住角色。

上下文策略按 DeepSeek V4 的 1M 窗口定标。自动模式会在 320K tokens 或 160 条消息时整理摘要，同时保留最近 48 条消息；工具结果会更早清理，避免无效内容挤占上下文。

角色预设按会话保存快照。修改默认预设只影响新会话，旧会话仍能保持原来的角色名、开场白和提示词版本。所有外部事实都应保留来源，遇到暂时不可用的搜索或天气服务时会明确降级。`;

type MockOptions = {
  onboarding?: boolean;
  longHistory?: boolean;
  assistantReply?: string;
};

export async function installApi(page: Page, options: MockOptions = {}) {
  let onboardingCompleted = options.onboarding ?? true;
  const user = () => ({
    id: "00000000-0000-4000-8000-000000000001",
    username: "release_demo",
    model: "deepseek-v4-flash",
    timezone: "Asia/Hong_Kong",
    api_key_configured: true,
    onboarding_completed: onboardingCompleted,
    created_at: "2026-07-27T00:00:00Z",
  });
  const auth = () => ({
    access_token: "e2e-access-token",
    token_type: "bearer",
    expires_in: 900,
    user: user(),
  });
  const account = {
    api_key_configured: true,
    model: "deepseek-v4-flash",
    models: [
      {
        id: "deepseek-v4-flash",
        label: "DeepSeek V4 Flash",
        description: "Fast V4 model with thinking and tool support",
        context_window: 1_000_000,
        max_output_tokens: 384_000,
      },
      {
        id: "deepseek-v4-pro",
        label: "DeepSeek V4 Pro",
        description:
          "Higher-capability V4 model with thinking and tool support",
        context_window: 1_000_000,
        max_output_tokens: 384_000,
      },
    ],
  };

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const json = (body: unknown, status = 200) =>
      route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });

    if (path === "/api/auth/refresh" && method === "POST") return json(auth());
    if (path === "/api/auth/me" && method === "GET") return json(user());
    if (path === "/api/auth/me/onboarding" && method === "PUT") {
      onboardingCompleted = true;
      return json(user());
    }
    if (path === "/api/auth/me/settings") return json(account);
    if (path === "/api/auth/me/context") return json(contextPolicy);
    if (path === "/api/presets") return json({ presets: [preset] });
    if (path === "/api/chat/conversations" && method === "GET") {
      return json({ conversations: [conversation] });
    }
    if (path === "/api/chat/history") {
      return json({
        conversation_id: conversation.id,
        messages: [
          {
            id: "30000000-0000-4000-8000-000000000001",
            role: "user",
            content: "请说明当前发布状态。",
            sequence: 1,
            created_at: "2026-07-27T00:00:01Z",
          },
          {
            id: "30000000-0000-4000-8000-000000000002",
            role: "assistant",
            content:
              options.assistantReply ??
              (options.longHistory === false ? "频道已连接。" : longReply),
            sequence: 2,
            created_at: "2026-07-27T00:00:02Z",
          },
        ],
        next_cursor: null,
      });
    }
    if (path.endsWith("/preset") && method === "PUT") return json(conversation);
    if (path === "/api/auth/logout" && method === "POST") {
      return route.fulfill({ status: 204, body: "" });
    }
    return json({ error: { code: "E2E_ROUTE_MISSING", message: path } }, 404);
  });
}
