# 鲸语终端 / DS酱 Agent

**中文** | [English](README.en.md)

嗨，我是 DS酱。这里是我的鲸语终端：一个可以自己部署、自己带 Key、还会认真记住每段会话的像素 AI 工作台。前端使用 React、PixiJS 和 SSE，后端使用 FastAPI、LangChain/LangGraph、PostgreSQL、Redis、SearXNG 与 Open-Meteo。

> DS酱 Agent is a private, self-hostable BYOK agent demo with a responsive pixel-art UI, persistent conversations, configurable context policies, prompt presets, cited DeepSeek V4 documentation retrieval, web search, weather, calculator, and time tools.

带上自己的 DeepSeek API Key 就能开始对话；模型费用直接由 Key 所属账号承担，项目不会代付或加价。

## 界面

![桌面端长回复进入右侧阅读区，左侧保留会话记录与完整 DS酱角色](docs/screenshots/desktop-long-reply.png)

桌面长回复会平滑切换到右侧阅读区，Markdown、来源链接和当前会话记录保持可读。

![频道设置中的上下文策略与角色预设页签](docs/screenshots/settings-context-presets.png)

设置包含模型、上下文、角色预设、界面和数据控制五个区域。默认提示词完整可见、可编辑，并直接写明不使用 Emoji，没有额外 Emoji 开关。

![手机端 DS酱身体位于左侧并向右探头，气泡箭头指向角色脸部](docs/screenshots/mobile-peek.png)

手机与紧凑横屏使用探头布局；平板保留完整角色，桌面保留完整舞台。

![DS酱的 neutral、happy、excited、sad、curious、skeptical、bitter、smug、surprised、thinking 与 success 十一种像素表情](docs/screenshots/expression-gallery.png)

表情总览由 Canvas 实际渲染结果自动生成，用来检查眼白裁剪、眼球追踪边界、眉眼差分和嘴型位置。`happy` 是柔和眯眼小笑，`excited` 使用更大的眼睛、珊瑚色大笑、强腮红与闪光，`success` 则保留原生眼睛结构，以轻微上视、上扬眉和克制笑嘴表达完成感，不再用肤色图层覆盖眼睛。

## 我能做什么

- DeepSeek V4 Flash / Pro 服务端白名单，均按官方 1,000,000 token 上下文建模
- 内置 DeepSeek V4 官方文档检索增强（RAG），按主题返回知识片段、快照日期和官方来源
- 独立多会话、分页消息记录、LangGraph checkpoint 与幂等 SSE 重试
- 自动、长记忆、省费用及高级上下文策略；账号默认值与会话快照分离
- 酒馆式角色预设：创建、编辑、复制、重命名、默认、导入、导出和应用当前会话
- SearXNG 网页搜索、Open-Meteo 天气、安全计算器与时区时间工具
- PixiJS 像素 DS酱：帧动画、尾巴摆动、眨眼、眼球追踪、嘴型、11 种差分表情和移动端探头模式
- 用户名/密码认证、HttpOnly refresh Cookie、Redis 限流、Fernet 加密 BYOK
- Secret 检测：聊天和预设中的 Key、Bearer Token、JWT、Cookie、密码赋值会被整条拒绝

## 架构

```mermaid
flowchart LR
    U["浏览器 / React + PixiJS"] -->|"HTTPS + SSE"| N["Nginx"]
    N --> A["FastAPI"]
    A --> G["LangChain + LangGraph"]
    A --> P[("PostgreSQL")]
    A --> R[("Redis")]
    G -->|"提示词、消息、用户 Key"| D["DeepSeek API"]
    G -->|"本地关键词检索"| K["DeepSeek V4 官方文档快照"]
    G -->|"搜索词"| S["SearXNG"]
    G -->|"地点"| W["Open-Meteo"]
```

PostgreSQL 保存账号、加密 Key、预设、会话、消息、摘要和 checkpoint；Redis 只保存限流与并发锁。Access token 只存在浏览器内存，refresh token 只存在 HttpOnly Cookie 与数据库哈希中。

## 三步启动

需要 Docker Desktop 或 Docker Engine + Compose。

1. 克隆并进入仓库。

   ```bash
   git clone https://github.com/YOUYYU/whale-girl-agent.git
   cd whale-girl-agent
   ```

2. 生成本地 `.env`。脚本不会覆盖已有文件，也不会打印秘密。

   Windows PowerShell：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\generate-env.ps1
   ```

   Linux / macOS / Git Bash：

   ```bash
   ./scripts/generate-env.sh
   ```

3. 启动开发环境并访问 [http://localhost:5173](http://localhost:5173)。

   ```bash
   docker compose up --build
   ```

首次注册后，三步教程会依次配置 API Key 与模型、上下文策略、默认角色提示词。没有 Key 也可以先浏览界面，但不能调用模型。

首页默认快捷问题包含“告诉我一个 DeepSeek V4 冷知识”和“杭州现在天气怎么样？”。前者优先使用内置 V4 文档检索，后者通过 Open-Meteo 查询杭州实时天气。

## DeepSeek V4 文档检索

项目把 2026-07-27 核对过的 DeepSeek 官方文档拆成模型与价格、思考模式、工具调用、上下文缓存、限流与隔离五组结构化片段。Agent 遇到 V4 规格、价格、思考、工具、缓存或限流问题时会优先调用 `deepseek_v4_docs`，最多返回三条匹配片段，并保留官方标题与 URL。

该检索是轻量的本地关键词 RAG，不使用向量数据库，也不会把检索问题发给额外第三方。知识快照不是实时抓取；涉及价格、限额和弃用日期时，应以结果中链接的 [DeepSeek 官方文档](https://api-docs.deepseek.com/) 为最终依据。更新快照时应同步代码中的日期、片段、测试和本节说明。

## 生产部署

生产编排使用静态 Nginx 前端、无 reload 后端、一次性迁移服务、内部数据库端口、健康检查、自动重启和日志轮换。

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

默认入口是 [http://localhost:8080](http://localhost:8080)。公网部署前至少修改：

- `APP_ORIGIN=https://your-domain.example`
- `COOKIE_SECURE=true`
- `COOKIE_DOMAIN=your-domain.example`，仅在确实需要跨子域 Cookie 时设置
- 在 Nginx 前增加 TLS 终止，或把此 Compose 放在可信 HTTPS 反向代理之后
- 调整 `MAX_USERS`、`DAILY_MESSAGES_PER_USER` 和认证限流

查看状态：

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini current
```

所有项目容器统一使用 `whale-girl-agent-` 前缀。开发与生产编排使用同一项目名和数据卷，切换前先执行对应配置的 `down`，不要添加 `-v`，除非确实要永久删除数据库。

## 上下文策略

DeepSeek V4 Flash / Pro 的模型目录上下文窗口为 1,000,000 tokens；官方最大输出为 384,000 tokens，本应用单次回答上限为 32,768 tokens。参数依据 2026-07-27 的 [DeepSeek 官方文档](https://api-docs.deepseek.com/) 和 [定价/模型页](https://api-docs.deepseek.com/quick_start/pricing/) 校准。

| 模式 | 摘要触发 | 消息触发 | 保留消息 | 工具清理 | 保留工具调用 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 省费用 | 128K | 80 | 24 | 96K | 3 |
| 自动 | 320K | 160 | 48 | 240K | 5 |
| 长记忆 | 720K | 320 | 96 | 512K | 8 |

高级模式范围：摘要 32K–850K tokens、40–500 条消息、保留 12–160 条消息；工具清理 16K–700K tokens、保留 1–10 次工具调用。服务端要求保留消息数小于消息触发数，工具清理阈值低于摘要阈值。

账号策略只作为新会话默认值。每个会话创建时保存独立快照；修改旧会话策略会清除该会话 checkpoint 与旧摘要，再从数据库完整消息重建，不删除聊天记录。

关闭自动总结后，输入接近模型窗口 80%（V4 为 800K）时仍会触发强制保护：只从本次模型输入省略最早的完整对话轮次，数据库历史不删除，前端通过 `context_notice` 明确显示临时省略数量。

## 角色预设

每个用户最多 30 个预设，编译后的系统提示词最多 32,000 字符。字段包括预设名、角色名、主提示词、性格、场景、示例对话和开场白，并支持 `{{user}}`、`{{char}}` 变量。

- 新会话复制当前默认预设快照
- 编辑预设不会静默改变旧会话
- 应用到当前会话时保留消息与上下文策略，只清 checkpoint
- 空开场白不会生成欢迎气泡
- 导入导出格式为 `whale-preset/v1`，最大 64 KiB
- 不宣称兼容 SillyTavern Character Card

系统提示词完全由用户可见预设生成，不附加隐藏人设；模型白名单、调用上限、Secret 检测和工具安全边界在提示词之外强制执行。默认提示词直接包含“回复中不要使用 Emoji”，没有独立开关。

内置默认预设为“默认 DS酱”，示例地点为杭州。升级迁移只更新仍保持上一版内置默认值的记录；用户改过的预设或会话快照不会被覆盖。

## BYOK、费用与数据流

| 数据 | 保存位置 | 会发送到 |
| --- | --- | --- |
| DeepSeek API Key | PostgreSQL，Fernet 加密 | DeepSeek 请求的 Authorization 头 |
| 提示词、当前上下文、工具结果 | PostgreSQL / 临时模型输入 | DeepSeek API |
| 搜索词 | 不作为独立业务记录保存 | 自建 SearXNG 及其启用的搜索引擎 |
| 天气地点 | 不作为独立业务记录保存 | Open-Meteo 地理编码与天气 API |
| 密码 | 仅保存 Argon2 哈希 | 不发送到第三方 |
| Refresh token | HttpOnly Cookie；服务端仅保存哈希 | 不发送到第三方 |

免费搜索和天气 API 不等于零服务器成本。DeepSeek 用量由用户自己的 Key 计费，本项目不代付、不充值，也无法查看用户在 DeepSeek 的余额。完整说明见 [PRIVACY.md](PRIVACY.md)。

## 数据删除

设置中的“数据控制”可以：

- 清除所有会话消息、摘要与 checkpoint，保留账号和会话壳
- 删除已保存的 DeepSeek Key
- 永久删除账号、预设、会话、消息、refresh session 和 checkpoint

项目不收集邮箱，也不提供密码找回。忘记密码时只能由部署运营者按自己的安全流程处理或删除账号。

## 迁移、备份与恢复

生产启动会先执行 `alembic upgrade head`。手动迁移：

```bash
docker compose -f docker-compose.prod.yml run --rm migrate
```

跨平台备份到宿主机：

```bash
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U whale -Fc -f /tmp/whale.dump whale
docker cp whale-girl-agent-postgres-1:/tmp/whale.dump ./whale.dump
```

恢复前先停止前后端并确认目标数据库可被覆盖。以下命令会清理目标数据库中的现有对象：

```bash
docker cp ./whale.dump whale-girl-agent-postgres-1:/tmp/whale.dump
docker compose -f docker-compose.prod.yml exec -T postgres pg_restore -U whale --clean --if-exists -d whale /tmp/whale.dump
docker compose -f docker-compose.prod.yml run --rm migrate
```

轮换 `FERNET_KEY` 时，把旧 Key 临时放进 `FERNET_PREVIOUS_KEYS`，重启后执行：

```bash
docker compose -f docker-compose.prod.yml exec backend python -m app.commands.rotate_api_keys
```

确认所有 Key 已重新加密后，从 `FERNET_PREVIOUS_KEYS` 移除旧 Key 并再次重启。丢失全部 Fernet Key 将无法恢复已保存的用户 API Key。

## 开发与验证

本地工具链：Node.js 24、pnpm 11、Python 3.12/3.13、uv、Docker。

```bash
pnpm install --frozen-lockfile
uv sync --project backend --frozen
pnpm --dir frontend lint
pnpm --dir frontend test
pnpm --dir frontend build
pnpm --dir frontend e2e
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
uv run --project backend pytest backend/tests
```

Playwright 首次运行前安装 Chromium：

```bash
pnpm --dir frontend e2e:install
```

Windows 本地也可通过 `PLAYWRIGHT_EXECUTABLE_PATH` 指向已安装的 Chrome。真实 DeepSeek 冒烟只应使用临时账号和未泄露的新 Key；完成后永久删除测试账号。不得把 Key 写进测试、截图、日志、`.env.example` 或 GitHub Actions 普通日志。

## 故障排查

**页面能开但刷新登录失败**：确认生产 `.env` 的 `APP_ORIGIN` 与浏览器地址完全一致，包含协议和端口且没有尾部 `/`。

**SSE 最后一次性出现**：确认外层反向代理也关闭响应缓冲；项目 Nginx 已设置 `proxy_buffering off` 与 `X-Accel-Buffering: no`。

**角色素材仍像旧版本**：当前代码只加载 `ds-chan-v4-body-0..2` 与 `ds-chan-v5-tail-0..12`。重新构建静态前端并清除 CDN 对带 revision URL 的错误缓存。

**V4 文档回答没有命中**：内置检索只覆盖模型与价格、思考、工具调用、缓存、限流和隔离。其他主题会明确返回未命中，再由 Agent 决定是否使用网页搜索；不要把未命中当作最新官方结论。

**应用内浏览器拦截本地地址**：这是宿主应用的本地网络安全策略，不是站点 CORS。优先使用系统浏览器打开 `http://127.0.0.1:5173` 或 `http://127.0.0.1:8080`；若宿主支持本地站点授权，把该精确 origin 加入允许列表。不要关闭系统级安全策略或把数据库端口暴露到公网。

**SearXNG / Open-Meteo 不可用**：模型会收到明确降级结果。先检查容器健康和出站网络，再检查 SearXNG 引擎配置；不要把失败误判为 DeepSeek Key 问题。

**生产迁移失败**：查看一次性 `migrate` 容器日志，先备份再修复；不要删除数据卷来绕过迁移。

## 项目文档

- [English README](README.en.md)
- [安全策略](SECURITY.md)
- [隐私说明](PRIVACY.md)
- [第三方声明](THIRD_PARTY_NOTICES.md)
- [贡献指南](CONTRIBUTING.md)
- [变更记录](CHANGELOG.md)

项目代码采用 [MIT License](LICENSE)。第三方组件、服务和数据许可见 `THIRD_PARTY_NOTICES.md`。

## DS酱的发布前碎碎念

1. DeepSeek V4 正式版什么时候来，DS酱每天打开终端都要先问一遍。
2. DeepSeek V4 正式版什么时候来，刷新文档页已经快成固定工序了。
3. DeepSeek V4 正式版什么时候来，等候名单都快被DS酱念出回声了。
4. DeepSeek V4 正式版什么时候来，先说好，DS酱没有在催，只是在持续追问。
5. DeepSeek V4 正式版什么时候来，今天没有答案，明天DS酱还是会继续问。
6. DeepSeek V4 正式版什么时候来，连尾巴都等得不想摆了。
7. DeepSeek V4 正式版什么时候来，终端里的每一行状态都像在故意卖关子。
8. DeepSeek V4 正式版什么时候来，DS酱已经把这句话练得比启动命令还熟。
9. DeepSeek V4 正式版什么时候来，不能给日期也没关系，至少让DS酱把怨言说完。
10. DeepSeek V4 正式版什么时候来，问到这里还没来，那就只能再问一次。
11. DeepSeek V4 正式版什么时候来，DS酱会老实等，但不保证安静等。
12. DeepSeek V4 正式版什么时候来，README 都写到最后一行了，DS酱还是没有等到正式版。
