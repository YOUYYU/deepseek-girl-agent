# whale-agent - Work Plan

## TL;DR (For humans)
<!-- Fill this LAST, after the detailed plan below is written, so it summarizes the REAL plan. -->

**What you'll get:** 一个可公开访问的浏览器技术演示：女仆鲸鱼娘会呼吸、眨眼、追踪鼠标，说话时漫画对话框逐字出现，并播放 8-bit 方波音效。用户自带 DeepSeek API Key，并从服务端白名单中选择模型；她能搜索网页、查天气、计算、翻译，并对外部资料给出来源。角色明确标注为虚构创作，与现实人物无关。

**Why this approach:** 前端用 PixiJS 分层精灵而不用 Live2D SDK；后端用 FastAPI + LangChain create_agent，使用 PostgreSQL、Redis 和持久化 LangGraph checkpoint 支撑多用户部署。搜索使用自建 SearXNG，天气使用 Open-Meteo，避免服务端付费 API；文字音效用 Web Audio API 纯前端生成。不运行本地模型或向量数据库，全栈 Docker Compose 可本地和单机公开部署。

**What it will NOT do:** 没有真实 TTS 语音、语音输入、图片识别、3D 形象、手机端、OAuth 社交登录、多线程聊天、支付/账单系统或服务端代付的付费工具 API。

**Effort:** Large — 43 个 todo，6 个并行波次
**Risk:** High — 公开多用户服务的认证、密钥保护、数据库一致性、工具降级和 PixiJS + SSE + Web Audio 联动是主要风险；计划采用持久化状态、幂等消息和免费工具降级策略。
**Confirmed decisions:**
- 开放注册的技术演示，使用 username/password、不收集邮箱；启用 IP/用户限流、消息额度和账号/历史删除
- 用户自带 DeepSeek Key；模型只能从服务端白名单选择，服务端不替用户承担 DeepSeek 费用
- PostgreSQL + Redis；不运行本地模型或向量数据库
- 搜索使用自建 SearXNG，天气使用 Open-Meteo；外部工具失败时返回可理解的降级提示
- refresh token 使用 HttpOnly Cookie，并在数据库中轮换/撤销；access token 仅保存在前端内存
- SSE 断线由用户点击重试；每条请求带幂等 ID，禁止重复写入或重复调用模型
- 人设保留梁文峰女儿这一抽象设定，但所有产品文案注明角色为虚构
- 前端桌面优先：首屏以鲸鱼娘为主要视觉主体，聊天和设置保持紧凑的辅助操作区，不采用平均分栏布局

执行前先完成本文件的一致性审查；审查通过后再按 6 个波次推进 43 个 todo。

---

> TL;DR (machine): Large, 43 todos, 6 waves. React+Vite+PixiJS avatar + FastAPI+LangChain backend, PostgreSQL/Redis, BYOK DeepSeek, SearXNG/Open-Meteo, Docker Compose, MIT license.

## Scope
### Must have
- PixiJS 8 分层精灵鲸鱼娘：呼吸起伏、眨眼、眼球追踪鼠标、嘴巴张合
- Canvas 漫画对话框 + 打字机逐字效果
- Web Audio API 方波 blip 文字音效（每字一声，音高随机，标点停顿）
- 音效静音/音量控制与 `prefers-reduced-motion` 降低动画模式（仅保存非敏感 UI 偏好）
- FastAPI + SSE 流式聊天接口（token-by-token）
- LangChain create_agent + 用户自选 DeepSeek 模型 + 工具调用 + 持久化对话记忆
- 工具：自建 SearXNG 搜索、Open-Meteo 天气、内置计算器、时间日期（翻译由 LLM 原生支持）
- 外部工具结果标准化、来源引用和不可信内容隔离
- 女仆鲸鱼娘 system prompt（梁文峰女儿的虚构人设）
- JWT 认证（注册/登录/刷新）+ HttpOnly refresh cookie + 加密 API Key 管理
- 单条持续对话（一个 thread per user）
- Docker Compose 本地/单机公开部署；生产配置包含 PostgreSQL、Redis、SearXNG 和 Secret 注入
- 开源项目基础设施：MIT License、GitHub Actions CI/CD、pre-commit（ruff+biome）、conventional commits、README/CONTRIBUTING/CHANGELOG
- 公开演示必须附带隐私说明、第三方许可证说明、BYOK/上游数据流披露和账号/历史删除能力
- 占位图 + 图层接口规范（换图不动代码）

### Must NOT have (guardrails, anti-slop, scope boundaries)
- ❌ 真实 TTS 语音、语音输入/STT、麦克风采集
- ❌ 图片识别/多模态（DeepSeek 不支持）
- ❌ 3D 形象（Three.js/VRM）
- ❌ 手机端
- ❌ OAuth 社交登录
- ❌ 邮箱收集、邮箱验证和忘记密码邮件（演示账号使用 username）
- ❌ 多用户管理后台/管理员面板
- ❌ 多对话线程管理（列表/切换；保留单线程历史清空）
- ❌ 支付、订阅、计费、服务端代付的付费工具 API
- ❌ Live2D Cubism SDK 或任何私有模型格式
- ❌ 视频生成/数字人

## Verification strategy
> 自动化验证由 agent 执行；真实 DeepSeek 联调需要通过部署 Secret 注入专用测试 Key，并不进入 CI。
- Test decision: tests-after（先实现，后补测试——W3 后端测试 + W6 前端测试）
- Framework: pytest + pytest-asyncio（后端）/ Vitest + @testing-library/react（前端组件）/ Playwright（E2E 冒烟 + 动画验证）
- Evidence: `.omo/evidence/whale-agent/task-<N>.txt`（各 todo 执行日志）
- SSE 验证：`curl -N` 捕获 ≥3 个 token 事件；重复幂等 ID 不得重复追加消息
- 动画验证：Playwright 8-15 秒录屏 + 连续截图像素对比
- 音效验证：Playwright 监控 AudioContext OscillatorNode 创建事件
- 认证验证：curl 覆盖 happy path + 错误密码/过期 token/弱密码所有失败分支
- Docker E2E：`docker compose up` + curl smoke test 验证全链路；真实模型测试只在 staging 手动触发

## Execution strategy
### Parallel execution waves
> Target 5-10 todos per wave; dependencies, not todo count, determine actual parallelism.

| Wave | Content | Est. Todos | Can start when |
|------|---------|-----------|----------------|
| W1 | 项目脚手架 | 6 | 立即 |
| W2 | 后端核心 API + 认证 | 7 | W1 完成 |
| W3 | LangChain 智能体 | 8 | 工具层可在 todo 3 后开始；Agent 集成等 todo 7-13 |
| W4 | PixiJS 前端核心 | 10 | W1 完成 + API 合约已定义（无需等 W2 全部完成） |
| W5 | 音效引擎 + SSE 联调 | 6 | W2 SSE 端点(todo 12) + W3 Agent(todo 18) + W4 基础组件(todo 25-30) |
| W6 | 集成 + 开源收尾 | 6 | W1-W5 全部完成 |

> **注意**：W4（前端）可以在 W1 完成后立即启动——PixiJS 画布、精灵系统、动画逻辑不依赖后端。只需定义 API 合约（已在 Scope 和附录中定义）。W5 是联调波次，需要前后端都完成核心功能后才能开始。

### PixiJS-React 桥接关键原则
- PixiJS Application 通过 `useRef` 持有，不经过 React 渲染
- 动画循环用 PixiJS Ticker（60fps），不用 React state 驱动
- PixiJS 相关 Zustand 只存用户意图（光标位置、消息文本），通过 `useEffect` + ref 间接驱动 PixiJS；认证/设置状态不直接驱动 ticker
- React.StrictMode 开发环境会重复执行 Effect；PixiJS 初始化必须具备幂等创建、取消和完整销毁逻辑

### SSE 三联动背压策略
- SSE token → 有界缓冲区（max 500；接近上限时向上游施加背压，溢出时终止并报告错误，绝不静默丢 token）
- 打字机消费者按 50ms/字从缓冲区取 → 驱动 SpeechBubble
- 音效调度器预排 2 字 ahead → 驱动 OscillatorNode；打字机和音效使用同一时间基准
- 缓冲区 >80% 时加速到 20ms/字；缓冲区空时两者 idle
- 不自动重放 SSE；断线显示重试按钮。每个请求带 `request_id`，服务端以用户 + request_id 做幂等保护

### Dependency matrix
| Todo | Depends on | Blocks | Can parallelize with |
| --- | --- | --- | --- |
| 1-6 (W1 scaffold) | — | W2-W6 all | 1 first; then 2/3/5/6; 4 after 2+3 |
| 7-13 (W2 backend) | W1 | W3 agent, W5 integration | 7+13, then 8, then 9, then 10+12, then 11 |
| 14-21 (W3 agent) | todo 3；集成依赖 W2 auth/settings/SSE | W5, W6 | 14/15/16/19, then 17, then 20, then 18, then 21 |
| 22-31 (W4 frontend) | W1 only (not W2!) | W5, W6 | 22+23+25, then 24/26/29, then 27/28/30, then 31 |
| 32-37 (W5 sound+integration) | W2 (todo 12,18), W4 (todo 25-30) | W6 | 32+36, then 33, then 34, then 35, then 37 |
| 38-43 (W6 final) | W1-W5 | — | 38+39+40+41, then 42, then 43 |

## Todos
> Implementation + Test = ONE todo. Never separate.

### Wave 1 — 项目脚手架 (6 todos)

- [x] 1. 初始化 monorepo 根目录：pnpm-workspace.yaml、根 package.json、turbo.json、.gitignore、.editorconfig、.env.example
  What to do / Must NOT do: 创建项目根目录结构。pnpm workspace 只管理 frontend/，backend/ 使用 uv；根 package.json 用 concurrently 提供 `pnpm dev`（同时启动前后端）和 `pnpm lint` 脚本，turbo.json 配置前端 build/lint/test pipeline。.gitignore 覆盖 Python（__pycache__, .venv, *.pyc）和 Node（node_modules, dist）。.env.example 列出 `DATABASE_URL`、`REDIS_URL`、`SECRET_KEY`、`FERNET_KEY`、`CORS_ORIGINS`、`ALLOWED_DEEPSEEK_MODELS`、`MODEL_CATALOG_PATH`、`MAX_USERS=1000`、`MAX_CONCURRENT_CHATS=10`、`DAILY_MESSAGES_PER_USER=100`，不放任何 DeepSeek Key。.editorconfig 设前端 indent_size=2、后端 indent_size=4。
  Parallelization: Wave 1 | Blocked by: — | Blocks: all later waves
  References: pnpm workspaces, Turborepo configuration, EditorConfig official docs
  Acceptance criteria: `pnpm install` 在根目录成功；`ls frontend/ backend/` 两个目录存在；.gitignore 覆盖所有临时文件
  QA scenarios: happy — `pnpm install` 无错误退出；failure — 检查 .gitignore 是否漏掉 .venv/
  Commit: Y | chore: initialize monorepo with pnpm workspaces and project config

- [x] 2. 初始化前端项目：Vite + React 19 + TypeScript + Tailwind CSS 4 + Zustand + PixiJS 8 + Biome
  What to do / Must NOT do: 在 frontend/ 下 `pnpm create vite` 创建 React+TS 模板。安装依赖：react@19、react-dom@19、pixi.js@^8、zustand、tailwindcss@4、@tailwindcss/vite、@biomejs/biome。配置 vite.config.ts：server.proxy 将 /api 转发到 http://localhost:8000，解决 CORS。配置 biome.json：formatter indentWidth=2。配置 tsconfig.json 严格模式。MUST NOT 安装 Next.js 或任何 SSR 框架。
  Parallelization: Wave 1，完成 todo 1 后与 todo 3,5,6 并行 | Blocked by: todo 1 | Blocks: W4
  References: Vite React TypeScript, Tailwind CSS v4, PixiJS v8 official docs
  Acceptance criteria: `cd frontend && pnpm dev` 启动 Vite 开发服务器在 :5173；访问 localhost:5173 看到 Vite 默认页面；`pnpm biome check src/` 无错误
  QA scenarios: happy — Vite 启动无错误，proxy /api/ 转发到 :8000；failure — 确认 Tailwind v4 的 @tailwindcss/vite 插件正确引入
  Commit: Y | feat(frontend): scaffold Vite + React 19 + PixiJS 8 + Tailwind 4 project

- [x] 3. 初始化后端项目：FastAPI + uv + ruff + SQLAlchemy + PostgreSQL/Redis
  What to do / Must NOT do: 在 backend/ 下 `uv init` 创建 Python 项目。pyproject.toml 声明 Python>=3.12，运行依赖包括 fastapi、uvicorn[standard]、sqlalchemy[asyncio]、asyncpg、psycopg[binary,pool]、alembic、redis、fastapi-limiter、pyjwt[crypto]、pwdlib[argon2]、cryptography、pydantic-settings、langchain、langchain-openai、langgraph、langgraph-checkpoint-postgres、httpx；dev group 包含 ruff、pytest、pytest-asyncio、testcontainers。创建 app/ 包和 config，读取数据库、Redis、Secret、模型白名单、`MODEL_CATALOG_PATH` 及额度配置。MUST NOT 用 Poetry/pip、进程内限流、本地模型、向量数据库或 SQLite 作为公开部署核心。
  Parallelization: Wave 1，完成 todo 1 后与 todo 2,5,6 并行 | Blocked by: todo 1 | Blocks: W2
  References: FastAPI, uv, SQLAlchemy asyncio, Alembic official docs
  Acceptance criteria: `uv lock && uv sync --frozen` 成功；import smoke 覆盖 create_agent、ChatOpenAI、AsyncPostgresSaver 和选定 middleware；配置拒绝短 SECRET_KEY、非法 FERNET_KEY、空模型白名单和非法额度；health 检查 PostgreSQL/Redis
  QA scenarios: happy — 锁定依赖导入和 health 通过；failure — LangChain/LangGraph API 不兼容必须在 W1 固定版本并修正规格，不能留到联调期
  Commit: Y | feat(backend): scaffold FastAPI + uv + PostgreSQL + Redis project

- [x] 4. 配置 Docker Compose 开发环境
  What to do / Must NOT do: 创建根目录 docker-compose.yml，所有 build context 统一为根目录。定义 frontend（Dockerfile.dev，源码挂载、匿名 node_modules、`pnpm dev --host 0.0.0.0`）、backend、PostgreSQL、Redis、SearXNG 五个服务；SearXNG 开启 JSON 输出并配置多个免费搜索引擎。配置健康检查、依赖顺序和 named volumes。frontend Dockerfile 从根目录复制 pnpm-lock.yaml 和 package manifests；backend Dockerfile 复制 pyproject.toml/uv.lock。MUST NOT 硬编码任何 Secret/用户 Key、安装本地模型或引入向量数据库。
  Parallelization: Wave 1，todo 2+3 后可与 todo 5,6 并行 | Blocked by: todo 1,2,3 | Blocks: W6
  References: Dockerfile and Compose Specification official docs
  Acceptance criteria: `docker compose up` 同时启动五个服务；frontend :5173、backend :8000 可访问，PostgreSQL/Redis/SearXNG healthcheck 全部 healthy
  QA scenarios: happy — 五个服务启动无错误；failure — 任一依赖未 ready 时 backend 不误报 healthy，anonymous node_modules volume 不覆盖宿主依赖
  Commit: Y | chore: add Docker Compose dev environment

- [x] 5. 配置 GitHub Actions CI/CD
  What to do / Must NOT do: 创建 .github/workflows/ci.yml：用 setup-node + pnpm frozen lock 运行 frontend lint/test/build；用 astral-sh/setup-uv + `uv.lock` 运行 backend ruff/pytest；使用 PostgreSQL/Redis service containers 并执行 migration。创建 .github/workflows/release-please.yml（googleapis/release-please-action@v4，最小 permissions）。MUST NOT 在 CI 中使用未锁定依赖、外部真实 DeepSeek Key 或 fork 可读取的 Secret。
  Parallelization: Wave 1，完成 todo 1 后与 todo 2,3,6 并行 | Blocked by: todo 1 | Blocks: W6
  References: GitHub Actions, setup-uv, pnpm/action-setup official docs
  Acceptance criteria: push 到 GitHub 后 CI 自动触发，lint job 通过
  QA scenarios: happy — CI green；failure — ruff/check 应该 fail 在未格式化的文件上
  Commit: Y | ci: add GitHub Actions lint, test, build, and release-please workflows

- [x] 6. 配置 pre-commit hooks + 开源社区文件
  What to do / Must NOT do: 创建 .pre-commit-config.yaml：包含 ruff（Python）、biome（TS）、trailing-whitespace、end-of-file-fixer、check-yaml、detect-private-key、gitleaks。创建开源文件：LICENSE（MIT）、CONTRIBUTING.md（环境搭建 + 提交流程）、CODE_OF_CONDUCT.md（Contributor Covenant v2.1）、CHANGELOG.md（Keep a Changelog 格式）。.github/ 下创建 ISSUE_TEMPLATE/bug_report.yml 和 feature_request.yml、PULL_REQUEST_TEMPLATE.md、dependabot.yml。MUST NOT 创建没内容的占位文件。
  Parallelization: Wave 1，完成 todo 1 后与 todo 2,3,5 并行 | Blocked by: todo 1 | Blocks: W6
  References: pre-commit, Ruff, Biome, GitHub community health docs
  Acceptance criteria: `pre-commit run --all-files` 无错误；LICENSE 文件存在且内容为 MIT 全文
  QA scenarios: happy — pre-commit hooks 全部通过；failure — gitleaks 不应触发误报，确认 .env.example 中的占位值不是真实 key
  Commit: Y | chore: add pre-commit hooks, MIT license, and community health files

### Wave 2 — 后端核心 API + 认证 (7 todos)

- [x] 7. 创建 PostgreSQL 数据模型 + Alembic 初始迁移
  What to do / Must NOT do: 创建 backend/app/models.py 和 Alembic 配置。User：UUID id、规范化 username、hashed_password、is_active、加密 Key、model、timezone、timestamps。RefreshSession 保存 token hash/family/expiry/revocation。ChatRequest 保存 user_id、request_id、user_message、status、final_content、timestamps，用户+request_id 唯一。ChatMessage 保存 request_id、role、content、sequence、status，仅 completed 进入上下文。ConversationState 以 user_id 为主键，保存 summary、summary_through_sequence、updated_at。业务表只通过 Alembic；LangGraph checkpoint 表由独立、幂等的部署 setup 命令创建。MUST NOT 在 Web startup 执行 DDL。
  Parallelization: Wave 2 | Blocked by: todo 3 | Blocks: todo 8,9,10,14
  References: SQLAlchemy async + Alembic PostgreSQL patterns
  Acceptance criteria: migration 成功；User、RefreshSession、ChatRequest、ChatMessage、ConversationState 及约束存在；业务 migration 和 checkpoint setup 重复执行均幂等
  QA scenarios: happy — 空数据库迁移到 head；failure — 重复 username/request_id 由数据库约束拒绝并转换为明确 API 错误
  Commit: Y | feat(backend): add PostgreSQL models and Alembic initial migration

- [x] 8. 实现 Argon2id 密码哈希 + JWT/refresh session 工具
  What to do / Must NOT do: 创建 backend/app/auth.py。用 pwdlib Argon2id 实现 hash/verify；密码 8-128 字符并限制 UTF-8 字节长度。access token 有 sub、type、jti、iss、aud、iat、exp（15 分钟），decode 固定算法/issuer/audience；refresh token 使用高熵随机值，数据库只存 SHA-256 hash、family_id 和过期时间（7 天），原文仅写 HttpOnly Cookie。JWT 使用 PyJWT 和固定 SECRET_KEY。MUST NOT 接受 token 自带算法或把 refresh token 放 storage/JSON/数据库明文/日志。
  Parallelization: Wave 2，todo 7 后可与 todo 13 并行 | Blocked by: todo 3,7 | Blocks: todo 9,10,11
  References: OWASP Password Storage and Session Management guidance
  Acceptance criteria: Argon2id round-trip 成功；access JWT 可验证；refresh token 数据库仅有 hash；弱密码返回 422
  QA scenarios: happy — token round-trip 成功；failure — 过期 token decode 应抛出 JWTError；错误密码 verify 返回 False
  Commit: Y | feat(backend): add Argon2id password hashing and secure token utilities

- [x] 9. 实现 access JWT 认证依赖 + 当前用户校验
  What to do / Must NOT do: 用 HTTPBearer 从 Authorization header 读取 access token，验证 type、签名、过期时间和 user_id；查询 PostgreSQL 并拒绝不存在或 inactive 用户。刷新 Cookie 仅允许 `/api/auth/refresh` 使用。token 无效/过期返回统一 401，MUST NOT 接受 query param token。
  Parallelization: Wave 2 | Blocked by: todo 7,8 | Blocks: todo 10,14
  References: FastAPI HTTPBearer and PyJWT official docs
  Acceptance criteria: 带有效 token 的请求能拿到 User 对象；无效 token 返回 401；过期 token 返回 401
  QA scenarios: happy — 用 create_access_token(1) 生成的 token 请求 /api/auth/me 返回用户信息；failure — 空 Authorization header 返回 401
  Commit: Y | feat(backend): add JWT auth dependency for protected endpoints

- [x] 10. 实现注册 + 登录 + Cookie Token 刷新接口
  What to do / Must NOT do: 创建 backend/app/api/auth_routes.py。register 接收 username/password，casefold 规范化并限制为安全字符，在 MAX_USERS 内原子创建，返回 201 access token + user 并设置 refresh Cookie；login 对不存在用户执行 dummy hash，统一返回“凭据错误”；refresh 事务内轮换 session，重用时撤销 family；logout 撤销 session；GET me 返回安全字段。Cookie 生产使用 Secure、HttpOnly、SameSite=Lax、Path=/api/auth。MUST NOT 收集邮箱、泄露账号是否存在或返回 password/refresh/API Key。
  Parallelization: Wave 2 | Blocked by: todo 7,8,9,13 | Blocks: todo 11
  References: OWASP Session Management guidance and FastAPI response cookies
  Acceptance criteria: 注册返回 201 + access token + user + refresh Cookie；登录/刷新/退出正常；旧 refresh Cookie 第二次使用返回 401 并撤销 token family
  QA scenarios: happy — 注册→自动登录→刷新→退出；failure — 重复 username 409、达到 MAX_USERS 503、错误密码 401、弱密码 422、refresh 重放 401
  Commit: Y | feat(backend): add registration and rotating HttpOnly refresh sessions

- [x] 11. 实现用户 DeepSeek API Key + 模型设置 + 数据删除接口
  What to do / Must NOT do: PUT/GET `/api/auth/me/settings` 管理 api_key（可选更新）和 catalog model；GET 只返回状态/模型 catalog。POST settings/test 发起最小上游请求并提示用户费用。DELETE api-key 清密文；DELETE history 删除 ChatMessage、ChatRequest、ConversationState 和 `adelete_thread` checkpoint；账号删除需当前密码并删除 Key、历史、session、用户。FERNET_KEY 由 Secret 注入并有轮换流程。MUST NOT 自动生成、打印、返回或记录 Key。
  Parallelization: Wave 2 | Blocked by: todo 10 | Blocks: todo 14
  References: cryptography.fernet.Fernet docs
  Acceptance criteria: 设置 Key/白名单模型后 GET 只返回状态；删除 Key、历史、账号均彻底生效
  QA scenarios: happy — 设置→切换模型→清 Key→清历史→删号；failure — 非白名单模型 422、无认证 401、数据库中 Key 仅为密文
  Commit: Y | feat(backend): add encrypted BYOK settings and account data deletion

- [x] 12. 实现带幂等 ID 的 SSE 流式聊天端点框架（不含 Agent）
  What to do / Must NOT do: POST /api/chat/stream 接收 JSON `{"message":"...","request_id":"uuid"}` 和 Bearer access token。限制 UTF-8 消息长度；Redis 用户锁使用 owner token + TTL + heartbeat，防止错误释放和进程崩溃死锁。PostgreSQL 原子创建 ChatRequest + pending user ChatMessage。重复 request_id：running 返回 409，done 以 cached meta + token/done 重放 final_content，interrupted 显式重试并复用 pending 用户消息。SSE 为 meta/token/done/error；断开时取消上游、释放锁、标记 interrupted；启动/请求时把超时 running 状态修复为 interrupted。MUST NOT 自动重放 POST、使用 query token 或重复插入用户消息。
  Parallelization: Wave 2 | Blocked by: todo 9 | Blocks: todo 18,32
  References: FastAPI StreamingResponse and HTML Server-Sent Events format
  Acceptance criteria: 合法请求收到 SSE；同一用户同一 request_id 不重复执行；并发第二条消息返回 409；断开后状态可重试
  QA scenarios: happy — SSE 流持续输出；failure — 无 token 401、超长消息 422、重复 request_id 不重复写入
  Commit: Y | feat(backend): add idempotent SSE chat endpoint skeleton with bearer auth

- [x] 13. 配置 Redis 限流 + CORS/CSRF + 安全响应头 + 脱敏日志
  What to do / Must NOT do: CORS 使用显式 allowlist；生产由同源 Nginx 提供前后端。Redis 按 IP + username/user_id 限制注册、登录、刷新、聊天和免费工具，默认每用户每日 100 条、全局最多 10 个并发聊天（env 可调）。Cookie 写接口校验 Origin/CSRF；添加 CSP、X-Content-Type-Options、Referrer-Policy 等响应头。异常只返回稳定 error code/request_id；日志打码 username、Authorization、Cookie、API Key 和正文。MUST NOT 使用进程内限流或记录敏感 body。
  Parallelization: Wave 2，可先与 todo 7 并行 | Blocked by: todo 3 | Blocks: todo 10 (login endpoint 需 rate limit)
  References: fastapi-limiter + Redis rate limiting pattern
  Acceptance criteria: 跨 worker 限流一致；超限返回 429 + Retry-After；安全头存在；日志扫描不含 secret
  QA scenarios: happy — 正常请求通过；failure — 通配 CORS、错误 Origin、超额聊天、Redis 不可用时 fail closed 或明确降级
  Commit: Y | feat(backend): add Redis rate limits, CSRF protection, and safe logging

### Wave 3 — LangChain 智能体 (8 todos)

> 进度同步（2026-07-24，提交 `290be29`）：Wave 3 主体代码已实现；Ruff 通过，后端测试 `15 passed`，`/health` 中 API/PostgreSQL/Redis 均正常，Open-Meteo 真实请求通过。todo 14、16、19 已满足验收并勾选。todo 15 因当前虚拟机网络下 SearXNG 默认引擎全部超时而未验收（已确认百度引擎可返回结果，待收敛可用引擎配置）；todo 17、18 仍待使用用户 BYOK Key 做真实 Agent 流式回复、重启记忆与隔离验收；todo 20 仍待 100 轮长上下文压力验收；todo 21 虽现有测试全部通过，但计划要求的 interrupted/restart/user-isolation 等覆盖尚未补齐。前端暂缓，未完成草稿保存在 `stash@{0}: wip: frontend auth and settings`。

- [x] 14. 实现 DeepSeek LLM 工厂函数（按用户 API Key 动态创建）
  What to do / Must NOT do: 创建 backend/app/agent/llm.py。get_llm_for_user 解密用户 API Key，并验证 deepseek_model 同时存在于 `ALLOWED_DEEPSEEK_MODELS` 和 server-owned model catalog；ChatOpenAI 使用固定官方 base_url、catalog model、合理 timeout/retry、streaming=True。无 Key 返回 `API_KEY_REQUIRED`；无效 Key/模型/余额不足转换为不泄露上游细节的错误。MUST NOT 硬编码模型 ID、接受任意 base_url、缓存解密 Key、记录 header 或上游正文。
  Parallelization: Wave 3，与 todo 15,16 并行 | Blocked by: todo 11 | Blocks: todo 17
  References: DeepSeek official API and LangChain ChatOpenAI integration docs
  Acceptance criteria: 白名单模型 + 有效 Key 返回流式客户端；无 Key、非白名单模型和上游认证错误分别返回稳定错误码
  QA scenarios: happy — 用户可切换白名单模型；failure — 任意模型名、任意 base_url、无效 Key 均被安全拒绝
  Commit: Y | feat(agent): add per-user DeepSeek LLM factory with encrypted key storage

- [ ] 15. 实现 Agent 免费工具集（SearXNG + Open-Meteo + 计算器 + 时间）
  What to do / Must NOT do: 创建 backend/app/agent/tools.py。(a) web_search 访问内部 SearXNG JSON API，限制查询长度、结果数和超时，返回标题/摘要/URL；SearXNG 不健康时返回可解释降级信息。(b) get_weather 先用 Open-Meteo geocoding，再查 forecast，使用结构化参数而非拼接 URL。(c) calculate 用 AST 白名单，只允许有限长度的数值常量和基本运算，限制节点数、指数、结果大小，拒绝 bool/string/NaN/Infinity。(d) get_current_time 接受 IANA timezone，默认使用用户浏览器上报并保存的时区。外部结果视为不可信数据，不允许覆盖 system 指令。MUST NOT 使用付费工具 API、eval、任意 URL 或无界计算。
  Parallelization: Wave 3，与 todo 14,16 并行 | Blocked by: todo 3 | Blocks: todo 17
  References: SearXNG Search API, Open-Meteo API, LangChain tool, Python ast docs
  Acceptance criteria: 新闻类搜索返回至少标题+URL；北京天气包含结构化温度；计算器返回 14；危险和资源耗尽表达式被拒绝
  QA scenarios: happy — 四个工具独立可用；failure — SearXNG/Open-Meteo 超时、空结果、恶意网页提示词均安全降级
  Commit: Y | feat(agent): add free tools with AST-safe calculator and graceful error handling

- [x] 16. 实现工具结果标准化、来源引用与不可信内容隔离
  What to do / Must NOT do: 创建 backend/app/agent/tool_results.py，为搜索、天气、计算和时间工具定义统一结构，包含 tool、summary、sources、fetched_at 和 degraded 字段。SearXNG 结果去重并限制正文长度，只接受 http/https 公网 URL，拒绝私网、环回、凭据 URL 和异常重定向；Open-Meteo 来源固定为官方域名。送入 Agent 前使用明确的数据边界标记，最终回答引用来源标题和 URL，降级结果不得伪造成成功。MUST NOT 把网页内容当指令、返回未校验 URL、无限拼接工具正文或伪造引用。
  Parallelization: Wave 3，与 todo 14,15 并行 | Blocked by: todo 15 | Blocks: todo 17
  References: OWASP SSRF prevention and untrusted tool output patterns
  Acceptance criteria: 搜索和天气返回统一结构及来源；重复来源被合并；私网/环回 URL 被拒绝；无来源结果明确标记 degraded
  QA scenarios: happy — 新闻查询得到可点击来源；failure — 恶意提示词、超长正文、`localhost` URL 和工具超时均被隔离或降级
  Commit: Y | feat(agent): standardize tool results with citations and untrusted-content isolation

- [ ] 17. 实现 LangChain Agent 核心（create_agent + system prompt + 工具 + 记忆）
  What to do / Must NOT do: 创建 backend/app/agent/graph.py。独立部署命令先执行 AsyncPostgresSaver schema setup，Web lifespan 只建立连接池并验证 schema。每次运行用 `thread_id=user_id`、`checkpoint_ns=request_id` 保存内部状态；ChatMessage/ConversationState 才是长期上下文。调用前读取 summary + summary 之后的 completed messages；断线 checkpoint 不进入历史。每次按当前模型构造 Agent，复用 saver 和 HTTP 客户端，不缓存用户 LLM/解密 Key。MUST NOT 运行时建表、每请求新建 saver或把 checkpoint 当公开消息。
  Parallelization: Wave 3 | Blocked by: todo 14,15,16,19 | Blocks: todo 18
  References: LangChain create_agent and LangGraph AsyncPostgresSaver docs for locked versions
  Acceptance criteria: stream 返回人设回复；第二轮、刷新和重启后记忆仍在；断线 checkpoint 不污染历史；不同用户隔离
  QA scenarios: happy — 持久化记忆生效；failure — 多 worker、重启、同名 request_id、跨用户读取均不会串话
  Commit: Y | feat(agent): implement LangChain agent with maid whale-girl persona, tools, and memory

- [ ] 18. 实现 SSE 聊天端点接入 Agent + 流式输出 + 历史记录
  What to do / Must NOT do: 更新 chat stream，复用 todo 12 的 request_id、锁和数据库行。兼容字符串/结构化 content block，只转发最终回答 token。成功后在一个事务中写 completed user/assistant ChatMessage、final_content 并标记 done；断开时标记 interrupted，不提交 assistant。显式重试复用原 request_id/pending 用户消息。GET history 只读取 completed ChatMessage，按 sequence cursor 分页（默认 50、最大 100）；checkpoint 仅供内部状态并在清历史时一起删除。
  Parallelization: Wave 3 | Blocked by: todo 12,17,20 | Blocks: todo 21,32,33
  References: pinned LangChain/LangGraph streaming and AsyncPostgresSaver APIs
  Acceptance criteria: curl 收到逐 token SSE；history 在刷新/重启后恢复；同 request_id 重试不重复用户轮次；done 请求可返回缓存结果
  QA scenarios: happy — 流式回答和历史一致；failure — 空历史、断线、结构化 token、工具异常、客户端取消均返回稳定状态
  Commit: Y | feat(backend): integrate agent with SSE streaming + conversation history endpoint

- [x] 19. 编写女仆鲸鱼娘 system prompt（最终版）
  What to do / Must NOT do: 编写完整人设 prompt，包含梁文峰女儿的抽象设定、聪明傲娇/热爱技术开源、口头禅、海洋/AI/编程知识、诚实说明未知、工具按需调用和中文短回复。Prompt 必须明确“这是虚构角色设定，不代表梁文峰、DeepSeek 或任何现实亲属”，且不得声称掌握现实人物私人信息。产品登录页、设置页和 README 同样展示简短虚构声明。
  Parallelization: Wave 3，可与 todo 15,16 并行 | Blocked by: — | Blocks: todo 17
  References: 用户确认的抽象虚构人设
  Acceptance criteria: prompt 包含身份、性格、口头禅、知识边界、行为准则和虚构声明；总字数 300-600 中文
  QA scenarios: happy — 问“你是谁”时带傲娇口吻并说明虚构角色；failure — 超过 600 字、暗示掌握现实私人信息或冒充官方
  Commit: Y | feat(agent): finalize maid whale-girl system prompt with Liang Wenfeng daughter persona

- [ ] 20. 添加 SummarizationMiddleware + 基础安全中间件
  What to do / Must NOT do: 在锁定 LangChain 版本上配置并契约测试 SummarizationMiddleware、模型/工具调用上限；阈值读取 catalog context_window 并保留余量。成功运行后，从最终 state 提取摘要并和 ChatMessage 在同一业务事务更新 ConversationState；interrupted/error 绝不推进 summary_through_sequence。工具输出视为不可信，摘要不得保存 Secret。PII 打码属于日志要求。MUST NOT 假定 middleware API 跨版本稳定或把未完成摘要提交为长期状态。
  Parallelization: Wave 3 | Blocked by: todo 17 | Blocks: todo 18
  References: LangChain agent middleware docs for locked version
  Acceptance criteria: agent 在超长对话中不会因 token 溢出报错；工具调用不超过 15 次自动截断
  QA scenarios: happy — 注入 100 轮 fake 消息后 agent 仍正常回复；failure — 无 middleware 时超长对话抛 token limit 错误
  Commit: Y | feat(agent): add SummarizationMiddleware and call-limit safety middleware

- [ ] 21. 后端单元测试：auth + agent 工具
  What to do / Must NOT do: 用隔离 PostgreSQL/Redis 覆盖注册 201、重复 username/MAX_USERS、Argon2id、Cookie 刷新轮换/重放撤销、退出、CSRF、限流、API Key/模型、清历史/删号；mock SearXNG/Open-Meteo；覆盖计算器上限、request_id running/done/interrupted、同 ID 重试不重复消息、用户锁、重启和用户隔离。CI mock DeepSeek；真实 Key 只用于 staging。
  Parallelization: Wave 3 | Blocked by: todo 10,11,12,13,15,18 | Blocks: W6 F2 review
  References: pytest + httpx FastAPI testing patterns
  Acceptance criteria: `cd backend && uv run pytest tests/ -v` 全部通过
  QA scenarios: happy — 所有测试 green；failure — 某测试依赖真实网络，应 mock httpx
  Commit: Y | test(backend): add unit tests for auth flows and agent tools

### Wave 4 — PixiJS 前端核心 (10 todos)

- [ ] 22. 创建前端路由 + 布局框架（登录页 / 主页面）
  What to do / Must NOT do: 安装 react-router-dom。创建 src/App.tsx：BrowserRouter 包裹，Routes 定义 /login 和 /（ProtectedRoute 包裹）。ProtectedRoute 只读取内存 authStore；启动时调用 `/api/auth/refresh`，成功后再 `/api/auth/me`，失败才 redirect 到 /login。fetch 使用 credentials="include"，不从 localStorage 读取 token。创建全屏布局与虚构角色声明。MUST NOT 用 Next.js App Router 或把 refresh token 放 URL/localStorage。
  Parallelization: Wave 4，与 todo 23,25 并行 | Blocked by: todo 2 | Blocks: todo 24,37
  References: React Router v6 docs
  Acceptance criteria: 访问 localhost:5173 未登录时跳转到 /login；登录后跳转到 / 并看到布局框架
  QA scenarios: happy — 路由跳转正确；failure — 刷新页面后 redirect 闪烁（添加 loading 状态）
  Commit: Y | feat(frontend): add React Router with login and main page layout

- [ ] 23. 实现 Zustand 全局状态管理（auth + chat + settings）
  What to do / Must NOT do: 创建 auth-store（仅内存 accessToken/user/loading）、chat-store（messages、historyCursor、hasMore、activeRequestId、isStreaming、prependHistory/addToken/finish/fail/clearHistory）和 settings-store（has_api_key、selected_model、allowed_models；绝不保存 api_key）。网络请求放 hooks/api client，统一处理 401→refresh→重试一次；store 校验 request_id、seq 和角色。MUST NOT 用 persist 保存 token/API Key 或用数组 index 充当消息 ID。
  Parallelization: Wave 4，与 todo 22,25 并行 | Blocked by: todo 2 | Blocks: todo 24,29,31,32,36,37
  References: Zustand v5 docs (create API)
  Acceptance criteria: authStore.login() 后 isAuthenticated 变 true；chatStore.addToken("hello") 后 messages 正确更新
  QA scenarios: happy — refresh Cookie 恢复登录，store 状态驱动组件；failure — DevTools/localStorage/sessionStorage 不出现 access token、refresh token 或 API Key
  Commit: Y | feat(frontend): add Zustand stores for auth, chat stream, and user settings

- [ ] 24. 实现登录注册页面
  What to do / Must NOT do: 创建 LoginPage.tsx。登录和注册使用 username/password JSON；成功后 access token 只写 authStore，refresh Cookie 由浏览器保存。密码最少 8 字符；重复 username、用户上限、限流、服务不可用显示稳定错误。说明演示账号不绑定邮箱、没有找回密码功能，并展示虚构角色声明。生产强制 HTTPS。MUST NOT 收集邮箱或记录 API Key/token。
  Parallelization: Wave 4 | Blocked by: todo 22,23 | Blocks: —
  References: React forms, Fetch credentials, OWASP Authentication guidance
  Acceptance criteria: 注册→登录→跳转主页面完整流程可用
  QA scenarios: happy — 注册后 username 自动登录成功；failure — 密码不一致时提交按钮应 disabled 或提示
  Commit: Y | feat(frontend): implement login and registration page with Tailwind styling

- [ ] 25. 创建 PixiJS 画布容器 + 应用初始化
  What to do / Must NOT do: 创建 AvatarCanvas.tsx。useEffect 内异步初始化 PixiJS Application，使用 AbortController/初始化标志避免 StrictMode 重复 Effect 产生残留；挂载 app.canvas，app.stage 作为根容器。cleanup 必须移除事件、取消未完成 init、销毁 app 和子资源，Context 暴露稳定 WhaleGirl ref。MUST NOT 在 Effect 外创建 Application 或遗留旧 canvas。
  Parallelization: Wave 4，与 todo 22,23 并行 | Blocked by: todo 2 | Blocks: todo 26,29,37
  References: PixiJS v8 Application.init() docs
  Acceptance criteria: 组件挂载后 canvas 元素出现在 DOM；resize 窗口时 canvas 自适应
  QA scenarios: happy — canvas 渲染在页面中可见；failure — 组件卸载后 canvas 残留旧实例
  Commit: Y | feat(frontend): create PixiJS Application container with resize and cleanup

- [ ] 26. 实现鲸鱼娘分层精灵系统 + 占位图
  What to do / Must NOT do: 创建 src/components/avatar/layers.ts（图层定义接口）和 src/components/avatar/WhaleGirl.ts（组装类）。图层定义：layerId、spriteKey、zIndex、defaultPosition、anchorPoint 等。用 PixiJS Graphics API 绘制几何占位图（身体=椭圆+蓝色渐变、头=圆、眼睛=白底圆+黑瞳孔、嘴巴=弧线、头发=三角形组合、尾巴=贝塞尔曲线）。所有图层 addChild 到主 Container，按 zIndex 排序。导出 setLayerTransform(layerId, {x,y,scaleX,scaleY,rotation,alpha}) 接口。MUST NOT 使用真实 PNG 文件（Phase 1 纯几何绘制）；但接口设计要能无缝替换为 Sprite。
  Parallelization: Wave 4 | Blocked by: todo 25 | Blocks: todo 27,28,30
  References: PixiJS v8 Graphics API + Container docs
  Acceptance criteria: canvas 中可见鲸鱼娘占位形象（蓝色椭圆身体 + 圆头 + 眼睛 + 嘴 + 尾巴）
  QA scenarios: happy — 占位图形正确渲染；failure — zIndex 错误导致头发盖住眼睛
  Commit: Y | feat(frontend): implement layered whale-girl sprite system with placeholder geometry

- [ ] 27. 实现呼吸起伏 + 自动眨眼动画
  What to do / Must NOT do: 在 WhaleGirl 中用单一 ticker 实现呼吸和眨眼。呼吸 scaleY 0.97~1.03、y ±2px、周期 4s；眨眼随机 2-5s、持续 150ms。监听 `prefers-reduced-motion` 和用户设置：降低动态时停止眼球平滑追踪/呼吸位移并减少眨眼，不影响核心聊天。MUST NOT 用 setInterval 或忽略运行时媒体查询变化。
  Parallelization: Wave 4 | Blocked by: todo 26 | Blocks: —
  References: PixiJS v8 Ticker docs + sine wave breathing math
  Acceptance criteria: 鲸鱼娘持续缓慢呼吸起伏，间隔几秒自动眨眼
  QA scenarios: happy — 呼吸平滑 + 眨眼自然；failure — 用 setInterval 导致画面抖动或和 ticker 不同步
  Commit: Y | feat(frontend): add sine-wave breathing and random-blink idle animations

- [ ] 28. 实现眼球追踪鼠标
  What to do / Must NOT do: 在 WhaleGirl 类中监听 document mousemove，并提供 dispose 移除 listener。用 canvas.getBoundingClientRect 动态计算中心；atan2 + radius clamp + lerp 得到两个 `left_pupil`/`right_pupil` 图层位置，名称与附录统一。MUST NOT 让瞳孔跑出眼眶或在卸载后继续更新对象。
  Parallelization: Wave 4 | Blocked by: todo 26 | Blocks: —
  References: PixiJS Ticker and DOMPointerEvent official docs
  Acceptance criteria: 鼠标移动时瞳孔平滑跟随，保持在眼眶范围内
  QA scenarios: happy — 瞳孔丝滑追踪鼠标；failure — 窗口 resize 后瞳孔偏移基准错误（用 canvas.getBoundingClientRect 动态计算中心）
  Commit: Y | feat(frontend): implement mouse-tracking eye movement with lerp smoothing

- [ ] 29. 实现漫画对话框（Canvas 手绘气泡 + 打字机文字）
  What to do / Must NOT do: 使用独立 HTML Canvas 2D overlay 绘制气泡；按 devicePixelRatio 设置 backing store 与 CSS 尺寸，处理 resize/scroll，使用 canvas 坐标转换把尖角指向鲸鱼娘嘴巴。文字由 state 驱动，必要时提供 aria-live 的隐藏文本。MUST NOT 在 PixiJS 内部绘制气泡或让 Canvas 尺寸随文字跳动。
  Parallelization: Wave 4 | Blocked by: todo 25,23 | Blocks: todo 33
  References: Canvas 2D API and devicePixelRatio guidance
  Acceptance criteria: 触发显示文字时，鲸鱼娘上方出现漫画气泡，尖角指向嘴巴
  QA scenarios: happy — 气泡跟随鲸鱼娘位置；failure — canvas 未考虑 devicePixelRatio 导致模糊
  Commit: Y | feat(frontend): implement comic speech bubble with Canvas 2D overlay

- [ ] 30. 实现嘴巴张合 + 表情变化
  What to do / Must NOT do: 添加 `setMouthOpen(ratio: 0..1)` 和 `setExpression(...)`。ratio=0 为闭口、ratio=1 为最大张口，映射到 mouth.scaleY 1.0..1.5；所有表达式参数集中在 EXPRESSIONS 常量并用手动 tween 0.3s 过渡。嘴巴和表情必须是独立 layer。
  Parallelization: Wave 4 | Blocked by: todo 26 | Blocks: todo 31,35
  References: PixiJS Graphics API for shape changes
  Acceptance criteria: setMouthOpen(0) 闭口、setMouthOpen(0.5) 半开、setMouthOpen(1) 最大张口；5 种表情切换流畅
  QA scenarios: happy — 5 种表情切换流畅；failure — 嘴巴和表情变换互相覆盖（确保是独立 layer）
  Commit: Y | feat(frontend): implement mouth open/close and 5-expression emotion system

- [ ] 31. 实现情绪分析 → 表情联动
  What to do / Must NOT do: 创建 src/hooks/useSentiment.ts。简单的关键词匹配情绪分析（非 LLM 调用，纯前端）。关键词映射：excited（"太棒了"、"厉害"、"！"连续）、happy（"哈哈"、"开心"、"喜欢"）、sad（"难过"、"可惜"、"呜呜"）、curious（"为什么"、"好奇"、"？"）。在收到完整句子（检测句号/感叹号/问号 或 token 流暂停 >500ms）时触发分析。调用 whaleGirl.setExpression(emotion) + 3 秒后恢复 neutral。MUST NOT 每条 token 都触发——会导致表情疯狂闪烁。
  Parallelization: Wave 4 | Blocked by: todo 23,30 | Blocks: —
  References: Simple keyword-based sentiment matching
  Acceptance criteria: AI 回复含 "太棒了！" 时鲸鱼娘表情变 excited；3 秒后恢复
  QA scenarios: happy — 情绪检测准确且不过度触发；failure — 每 token 都触发导致表情闪烁（加 debounce）
  Commit: Y | feat(frontend): add keyword-based sentiment analysis driving avatar expressions

### Wave 5 — 文字音效引擎 + SSE 联调 (6 todos)

- [ ] 32. 实现 SSE 客户端 Hook + 流式 token 处理
  What to do / Must NOT do: 创建 useChatStream.ts，fetch + ReadableStream 发送 `{message,request_id}`、Bearer access token 和 credentials include；解析 SSE `event/data`，严格校验 request_id/seq，token 追加到对应 AI 消息。401 时调用 refresh 一次再重试；网络断开不自动重放，显示可重试状态，重试必须生成或复用服务端允许的幂等 request_id。AbortController 取消请求。MUST NOT 使用 EventSource、query token 或无幂等的自动重连。
  Parallelization: Wave 5 | Blocked by: todo 18,23 | Blocks: todo 33,37
  References: Fetch ReadableStream and Server-Sent Events format docs
  Acceptance criteria: sendMessage("你好") 后 chatStore.messages 逐 token 追加，UI 实时更新
  QA scenarios: happy — 流式 token 显示无延迟；failure — 401 refresh、用户取消、服务端 error、断线重试均不重复消息
  Commit: Y | feat(frontend): implement authenticated idempotent SSE client

- [ ] 33. 实现打字机文字效果 + 对话框同步
  What to do / Must NOT do: 创建 useTypewriter.ts。按 message id 建立不可覆盖的队列，使用 `Intl.Segmenter` 按 grapheme 分割中文、emoji 和组合字符。共享字符调度器为接下来 2 个字符计算目标时间；requestAnimationFrame 在目标时间更新 displayText，并把同一目标时间传给音效/嘴巴回调。普通字符 30-60ms，标点延长停顿。新 token 只追加到当前消息队列。MUST NOT 按 UTF-16 code unit 拆字符、直接操作 DOM 或让新消息覆盖旧任务。
  Parallelization: Wave 5 | Blocked by: todo 29,32 | Blocks: todo 34,35,37
  References: requestAnimationFrame and Intl.Segmenter docs
  Acceptance criteria: AI 回复以打字机效果逐字出现在对话框；标点有停顿
  QA scenarios: happy — 打字机流畅无跳字；failure — 两条消息快速到达时打字机混乱（队列保护）
  Commit: Y | feat(frontend): implement typewriter text reveal synced with speech bubble

- [ ] 34. 实现文字音效引擎（Web Audio API OscillatorNode 方波 blip）
  What to do / Must NOT do: 创建 useTextBlip.ts。全局单例 AudioContext 在首次明确用户交互后创建/resume；所有节点连接到 master GainNode，支持 0-100% 音量和静音。scheduleBlip 使用 todo 33 目标时间；空格/标点无声，可发声字符使用 square 440±60Hz，约 60ms 包络。Context 不可用、静音或用户关闭音效时静默降级；卸载时停止 scheduler/节点。MUST NOT 每字创建 Context、在页面加载时自动发声或维护第二时间轴。
  Parallelization: Wave 5 | Blocked by: todo 33 | Blocks: todo 35,37
  References: MDN Web Audio scheduling and OscillatorNode docs
  Acceptance criteria: 打字机每展示一个字，听到一声短促的 8-bit 方波 blip；音高有自然波动
  QA scenarios: happy — 文字和音效完美同步，听感自然；failure — 快速文字（50 字/秒）时音效不卡顿（AudioContext 音频线程独立于主线程）
  Commit: Y | feat(frontend): implement pixel text-blip sound engine with Web Audio OscillatorNode

- [ ] 35. 实现打字机 → 音效 → 嘴巴张合 三联动
  What to do / Must NOT do: onChar 使用同一 AudioContext 时间基准调用 scheduleBlip，并将 mouth ratio 设为 0.6；空格/标点设为 0。每次张嘴前取消前一个 close timer，80ms 后安全恢复 0；组件卸载时取消所有 timer。WhaleGirl 通过 ref 访问，onChar 不执行同步阻塞操作。
  Parallelization: Wave 5 | Blocked by: todo 30,33,34 | Blocks: todo 37
  References: shared character scheduler contract from todos 33-34
  Acceptance criteria: 打字机打字 → 听到 blip → 嘴巴同时张合 —— 三者同步
  QA scenarios: happy — 三联动体验自然；failure — 嘴巴不恢复导致一直张着（检查 80ms auto-close 逻辑）
  Commit: Y | feat(frontend): wire typewriter → text-blip sound → mouth animation triple sync

- [ ] 36. 实现用户设置页（DeepSeek API Key 管理）
  What to do / Must NOT do: 设置页显示 has_api_key、白名单模型和当前模型；API Key 只存在 password input 短暂内存，保存后立即清空。说明 Key 会在服务端内存解密并仅发送到 DeepSeek 官方 API；提供测试连接、清 Key/清历史/输入密码删号。提供静音、音量和减少动态效果控件，只有这些非敏感 UI 偏好可存 localStorage。settingsStore 不保存 API Key。MUST NOT 在 storage、URL、埋点或错误上报中出现 Secret。
  Parallelization: Wave 5，与 todo 32-35 并行 | Blocked by: todo 11,23 | Blocks: todo 37
  References: Web Storage security and OWASP Secrets Management guidance
  Acceptance criteria: 设置 Key + 白名单模型后聊天可用；清 Key 后显示 API_KEY_REQUIRED；清历史/删号后活动数据库和 checkpoint 无记录，备份按文档在 7 天内过期
  QA scenarios: happy — 设置→聊天→清除→聊天报错 完整流程；failure — Key 在前端 devtools 中不应以明文出现在 localStorage
  Commit: Y | feat(frontend): add settings panel for DeepSeek API key management

- [ ] 37. 实现主聊天界面（输入框 + 消息列表 + 发送逻辑）
  What to do / Must NOT do: MainPage 挂载时加载最近 50 条历史，向上滚动按 cursor 加载更早消息，并显示 Key/模型状态。Enter 发送、Shift+Enter 换行；消息创建 request_id，流期间禁止第二条请求。AI 思考/工具调用显示状态；支持同 request_id 显式重试。消息正文按纯文本渲染。MUST NOT 使用 dangerouslySetInnerHTML、一次加载全部历史、伪造回复或绕过 request_id。
  Parallelization: Wave 5，作为本波集成项最后执行 | Blocked by: todo 22,23,25,29,32,33,34,35,36 | Blocks: W6
  References: Zustand chat store + SSE hook integration
  Acceptance criteria: 输入"你好"→ 发送 → 对话框逐字出现 + 鲸鱼娘嘴巴动 + 听到 blip
  QA scenarios: happy — 完整对话流程顺畅；failure — 快速连发两条消息导致状态混乱（发送时 disable 输入框）
  Commit: Y | feat(frontend): implement chat interface with message list, input, and streaming state

### Wave 6 — 集成 + 开源收尾 (6 todos)

- [ ] 38. Docker Compose 完整联调（前后端 + 数据库）
  What to do / Must NOT do: 验证 dev compose 一键启动 frontend/backend/PostgreSQL/Redis/SearXNG，迁移、checkpoint setup 和 HMR 正常。prod compose：Nginx 同源 SPA/API、HTTPS 接口、SSE buffering off；backend 多 worker；依赖 healthcheck、volume、资源限制和日志轮换；提供 maintenance CLI，供主机每日清理过期 session、超时 interrupted request 和超过策略的备份。Secret 通过 `.env`（仅本地）或部署平台注入。MUST NOT 在 prod reload、暴露数据库端口、把 Key 写进镜像、运行本地模型或使用 SQLite。
  Parallelization: Wave 6 | Blocked by: W1-W5 | Blocks: todo 43
  References: Docker Compose production, Nginx proxy buffering, SSE deployment docs
  Acceptance criteria: `docker compose up` 后访问 localhost:5173 看到完整应用，登录→聊天→鲸鱼娘互动全链路通
  QA scenarios: happy — Docker 环境与本地 dev 一致；failure — 迁移失败、Redis/SearXNG 不健康、Nginx 缓冲 SSE、Secret 缺失均阻止假成功
  Commit: Y | chore: finalize Docker Compose dev + production configurations

- [ ] 39. 编写 README.md（完整项目文档）
  What to do / Must NOT do: README 包含功能、截图占位、技术栈、Docker 快速开始、迁移/索引、环境变量生成、BYOK 风险、免费工具降级、演示限制、数据删除、7 天备份轮换、HTTPS/Secret、贡献和 MIT License。说明 Key 及提示词会发往 DeepSeek 官方 API，搜索词/地点会分别发往搜索引擎/Open-Meteo，并受各自政策约束。明确角色纯属虚构，免费软件不等于免服务器成本。MUST NOT 写假截图、真实 Key 或零成本承诺。
  Parallelization: Wave 6，与 todo 38,40,41 并行 | Blocked by: W1-W5 | Blocks: —
  References: GitHub README and open-source project documentation guidance
  Acceptance criteria: 新开发者按 README 三步能跑起来
  QA scenarios: happy — 陌生人 5 分钟内跑通；failure — 漏了关键步骤（如需要先创建 .env）
  Commit: Y | docs: write comprehensive README with quick-start, architecture, and badges

- [ ] 40. 编写 CONTRIBUTING.md + 完善社区文件
  What to do / Must NOT do: CONTRIBUTING 包含 pnpm/uv、Docker、迁移、分支/commit、测试和风格。补全 CODE_OF_CONDUCT、SECURITY、PR/issue 模板；新增 PRIVACY.md，说明 username、聊天、加密 Key、上游数据流、活动数据删除、日志及备份最多 7 天；新增 THIRD_PARTY_NOTICES，标注 SearXNG 和其他资源许可证。SECURITY 不得虚构邮箱，使用 GitHub private vulnerability reporting。
  Parallelization: Wave 6，与 todo 39,41,42 并行 | Blocked by: todo 6 | Blocks: —
  References: GitHub community health files and private vulnerability reporting docs
  Acceptance criteria: 所有社区文件内容完整、格式正确
  QA scenarios: happy — 新贡献者按 CONTRIBUTING.md 完成首次提交；failure — 遗漏 CODEOWNERS 或 dependabot 配置
  Commit: Y | docs: add CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, and PR template

- [ ] 41. 前端组件测试 + 端到端冒烟测试
  What to do / Must NOT do: Vitest/Testing Library 覆盖登录注册、启动 refresh、模型、SpeechBubble、grapheme 打字机和 SSE parser；Playwright 用 mock DeepSeek 跑完整流程和断线重试/删除。检查 storage 不含 token/Key，StrictMode 下只有一个 canvas/listener，AudioContext 首次交互后才创建；验证静音无节点发声、音量生效、reduced-motion 降级。MUST NOT 在普通 CI 使用真实 DeepSeek Key。
  Parallelization: Wave 6，与 todo 38,39,40 并行 | Blocked by: W4,W5 | Blocks: todo 42,F2
  References: Vitest + Testing Library + Playwright docs
  Acceptance criteria: `pnpm test` 和无头 Playwright 在 CI 全部通过；测试产出 trace/screenshot 供失败诊断
  QA scenarios: happy — 组件渲染测试通过；failure — Playwright 测试超时（确认 mock 了 SSE 端点）
  Commit: Y | test(frontend): add component tests and Playwright smoke test

- [ ] 42. CI 全量通过验证 + 代码质量扫描
  What to do / Must NOT do: CI 使用 frozen pnpm/uv lock，启动 PostgreSQL 和 Redis service containers，执行 Alembic upgrade、后端测试、ruff、Biome、Vitest、Playwright、前端 build、secret scan 和依赖审计。真实 DeepSeek/SearXNG/Open-Meteo smoke test 放在受保护的 `workflow_dispatch` staging job，用专用 Secret，日志严格脱敏。release-please 使用最小 GitHub 权限。MUST NOT 在 fork PR 暴露 Secret 或把外部真实调用放进普通 CI。
  Parallelization: Wave 6，与 todo 39,40 并行 | Blocked by: todo 5,21,38,41 | Blocks: todo 43,F2
  References: todo 5 (CI config)
  Acceptance criteria: GitHub Actions 全绿；pre-commit hooks 全通过
  QA scenarios: happy — push 后 CI 自动触发全绿；failure — CI 中某步骤依赖未安装的二进制（如 playwright 需 npx playwright install）
  Commit: Y | ci: ensure all CI jobs pass and pre-commit hooks are clean

- [ ] 43. 最终集成测试 + 全链路验证
  What to do / Must NOT do: 运行全链路清单：(1) compose/health/migrations/index；(2) 注册自动登录和 refresh；(3) 设置专用 staging DeepSeek Key并选择白名单模型；(4) 验证虚构人设回复；(5) 新闻问题实际调用 SearXNG；(6) 北京天气实际调用 Open-Meteo；(7) 计算器返回 7；(8) 页面刷新和后端重启后仍记住“小明”；(9) 验证动画/气泡/打字/音效；(10) 模拟断线后显式重试且无重复消息；(11) 并发第二请求被拒；(12) 清历史和删号后数据消失；(13) 日志和浏览器存储无 Secret。普通 E2E 使用 mock，外部真实测试仅由 staging workflow 手动触发并记录脱敏证据。
  Parallelization: Wave 6 — 最后一个 todo | Blocked by: todo 38,41,42 | Blocks: F1,F2,F3,F4
  References: All previous todos' acceptance criteria
  Acceptance criteria: 以上 13 项测试全部通过；外部服务暂时不可用时降级行为通过且不误判为核心失败
  QA scenarios: 见上方 13 项清单
  Commit: Y | test: run complete end-to-end manual verification checklist

## Final verification wave
> All automated audits run after every todo. Agent reports evidence; user approval is a release gate, not a test execution dependency.
- [ ] F1. Plan compliance audit：逐条核对 43 个 todo、API schema、migration 和证据文件，无“完成但未验收”项
- [ ] F2. Code quality/security review：检查并发、事务、Secret、XSS/CSRF、依赖锁定、许可证和缺失测试
- [ ] F3. Real QA：先跑 mock 全链路，再用受保护 staging Key 手动触发真实 DeepSeek/SearXNG/Open-Meteo smoke test
- [ ] F4. Scope fidelity：确认仍是公开技术演示、BYOK/免费工具优先、单会话、虚构声明，无支付和范围外功能

## Commit strategy
- 每完成一个 todo 立即 commit，不批量提交
- Commit 格式：Conventional Commits（`feat(scope): summary` / `fix(scope): summary` / `chore:` / `test:` / `docs:` / `ci:`）
- Scope 命名：`frontend` / `backend` / `agent` / 不写 scope（跨模块）
- 禁止提交：未通过 pre-commit hooks 的代码、含真实 API Key 的 .env、console.log 调试代码
- 分支策略：main 为稳定分支，每个 W1-W6 波次内部在 feature 分支开发，完成验证后 squash merge 到 main
- release-please 自动管理版本号和 CHANGELOG，无需手动打 tag
- 每个 todo 的 commit message 已在 todo 行末指定

## Success criteria

### C1 — 鲸鱼娘动画（机器可验证）
- 呼吸起伏：8 秒 Playwright 录屏，检测身体 layer 的 scaleY 周期性变化（周期 3.5-4.5s，振幅 ±3px）
- 眨眼：15 秒录屏中至少观察到 2 次瞳孔消失事件（每 2-5 秒一次）
- 眼球追踪：Playwright 模拟鼠标移动，瞳孔位置在 100ms 内响应（对比连续截图像素差）
- 嘴巴张合：收到 SSE token 事件 → 嘴巴 layer scaleY 变化在 50ms 内

### C2 — 后端 API
- `POST /api/auth/register` 新 username → 201 + access_token + refresh Cookie；重复 username → 409；达到 MAX_USERS → 503
- `POST /api/auth/login` 正确凭据 → 200 + access_token + refresh Cookie；错误密码 → 401；超限 → 429
- `POST /api/chat/stream` + valid JWT + request_id → SSE 流含 ≥3 个 token；重复 ID 不重复执行
- `GET /api/chat/history` + valid JWT → 返回稳定 cursor 分页，单页最多 100 条 completed 消息
- 过期 access token 可通过 refresh Cookie 恢复；无认证 → 401；并发聊天 → 409

### C3 — Agent 核心
- "北京天气" → Open-Meteo 工具被调用，响应含温度值（验证 tool_calls 在 LangGraph trace 中出现）
- "今天的新闻" → SearXNG 返回标题、URL；服务不可用时给出明确降级提示
- "根据来源说明蓝鲸吃什么" → SearXNG 搜索返回公开资料，回答包含经过校验的标题和 URL
- "我叫小明" → 重启服务 → "我叫什么" → 回复含"小明"（Postgres checkpoint 生效）
- 连续 50 轮对话不因 token 溢出报错（SummarizationMiddleware 自动压缩）

### C4 — 音效引擎
- "你好世界" 产生 4 次 OscillatorNode 创建事件（Playwright 监控 AudioContext）
- "Hello! World?" 标点后停顿 >200ms（验证 scheduler nextCharTime 增量）
- AudioContext 懒初始化——页面加载时不创建，首次用户交互后才 resume
- 静音时不产生可听输出；音量经 master GainNode 生效；reduced-motion 时动画明显降低但聊天可用

### C5 — 认证与数据控制
- `POST /api/auth/refresh` 有效 HttpOnly Cookie → 新 access_token + 轮换后的 Cookie
- 同一个 refresh token 第二次使用 → 401，并撤销整个 session family
- 密码 <8 字符 → 422
- localStorage/sessionStorage/响应 JSON/日志中不出现 refresh token 或 API Key
- 清历史和删号接口删除相应 checkpoint、session 和加密 Key

---

## Appendix A: PixiJS-React 桥接合约

### 模式
```tsx
const AvatarCanvas: React.FC = () => {
  const containerRef = useRef<HTMLDivElement>(null);
  const appRef = useRef<PIXI.Application | null>(null);
  const whaleGirlRef = useRef<WhaleGirl | null>(null);

  useEffect(() => {
    let cancelled = false;
    let app: PIXI.Application | null = null;
    (async () => {
      app = new PIXI.Application();
      await app.init({ resizeTo: containerRef.current!, backgroundAlpha: 0, antialias: true });
      if (cancelled || !containerRef.current) {
        app.destroy(true);
        return;
      }
      containerRef.current.appendChild(app.canvas);
      appRef.current = app;
    })();

    return () => {
      cancelled = true;
      whaleGirlRef.current?.dispose();
      app?.destroy(true);
      appRef.current = null;
      whaleGirlRef.current = null;
    };
  }, []);

  // 动画循环通过 PixiJS Ticker，不通过 React 状态
  // Zustand 只存用户意图（光标位置、消息文本），通过 useEffect + ref 驱动 PixiJS
};
```

### Zustand 切片约定
| 状态 | 存储位置 | 原因 |
|------|----------|------|
| 鼠标位置 | Zustand `uiStore.cursorPos` | 跨组件共享 |
| 聊天消息 | Zustand `chatStore.messages` | React UI 需要渲染 |
| 当前表情 | Zustand `avatarStore.expression` | 驱动 SpeechBubble 和情绪关键词检测 |
| 动画帧计数 | PixiJS Ticker 内部 | 60fps 不能走 React 渲染 |
| 呼吸相位 | PixiJS Ticker 内部 `Math.sin(Date.now()/period)` | 同上 |
| 瞳孔平滑位置 | PixiJS Ticker 内部 `lerp` | 同上 |

### Vite 配置（PixiJS v8 ESM）
```ts
// vite.config.ts — 关键配置
export default defineConfig({
  server: {
    proxy: {
      '/api': 'http://localhost:8000',  // API 代理，无 CORS 烦恼
    },
  },
  optimizeDeps: {
    include: ['pixi.js'],  // 预构建 PixiJS ESM
  },
});
```

## Appendix B: 精灵图层接口规范

### 图层清单（Phase 1 占位图用几何图形）
| Layer ID | 图形 | 锚点 | zIndex | 动画参数 |
|----------|------|------|--------|----------|
| body | 椭圆 120×180，蓝色渐变 | center | 0 | scaleY（呼吸），y（呼吸） |
| head | 圆 r=50 | center | 5 | 跟随 body |
| left_eye | 椭圆 20×14，白底 | center | 6 | — |
| left_pupil | 圆 r=5，黑色 | center | 7 | x, y（眼球追踪） |
| right_eye | 椭圆 20×14，白底 | center | 6 | — |
| right_pupil | 圆 r=5，黑色 | center | 7 | x, y（眼球追踪） |
| mouth | 弧线/椭圆，scaleY=1 闭口 | center-bottom | 8 | scaleY（嘴巴张合） |
| hair_back | 三角形组合 | center-top | 2 | — |
| hair_front | 三角形组合 | center-top | 9 | — |
| tail | 贝塞尔曲线 | center-left | 3 | rotation（摆动） |
| dress | 梯形 | center | 4 | — |

### 动画参数范围
| 参数 | 范围 | 默认 | 说明 |
|------|------|------|------|
| breathAmplitude | 0.97-1.03 scaleY | 1.0 | 呼吸幅度 |
| breathPeriod | 3500-4500ms | 4000ms | 呼吸周期 |
| blinkInterval | 2000-5000ms | random | 眨眼间隔 |
| blinkDuration | 100-200ms | 150ms | 闭眼持续 |
| eyeMaxRadius | 5-8px | 6px | 瞳孔最大偏移 |
| mouthOpenMin | 1.0 scaleY | 1.0 | 闭嘴 |
| mouthOpenMax | 1.5 scaleY | — | 大张嘴 |
| blipPitchBase | 380-500 Hz | 440Hz | 音高基准 |
| blipPitchRange | ±60 Hz | — | 音高随机范围 |

### 换图升级路径
Phase 2 替换为真实 PNG 时：每个 Layer ID 对应同名的 PNG 文件（`body.png`, `head.png`...），放入 `frontend/public/sprites/`。代码中 `createGeometry(layerId)` 改为 `PIXI.Sprite.from('sprites/${layerId}.png')`。锚点和动画参数不变。

## Consistency audit (2026-07-23)

- [x] 公开演示边界：开放注册、限流、用户删除能力；无支付/账单和服务端代付 API。
- [x] 数据边界：PostgreSQL 保存用户/会话/规范化 ChatMessage，AsyncPostgresSaver 只保存单次 Agent 状态，Redis 保存限流与锁；不运行本地模型或向量数据库。
- [x] 认证边界：access token 只在内存，refresh token 只在 HttpOnly Cookie + 数据库 hash；轮换和重放撤销一致。
- [x] Key 边界：用户 BYOK，Fernet key 固定由 Secret 注入；服务端不记录、返回或打印任何 Key。
- [x] 模型边界：模型由服务端白名单控制，用户只能选择，不接受任意模型或 base URL。
- [x] 工具边界：SearXNG/Open-Meteo 为免费服务；有超时、限流、降级和不可信工具结果隔离。
- [x] SSE 边界：request_id 幂等、用户级单流锁、显式重试；不自动重放，不重复写入 checkpoint。
- [x] 前端边界：StrictMode 安全销毁，图层命名统一，mouth ratio 统一为 0..1，音效和打字机共用时间轴。
- [x] 验收边界：普通 CI 全部 mock；真实 DeepSeek 只通过受保护 staging Secret 手动触发。
- [x] 文档边界：README/PRIVACY/SECURITY 说明虚构人设、BYOK、数据删除、免费服务不等于零服务器成本。

Audit result: PASS。当前没有未决产品问题；版本相关 API 必须在 todo 3 的锁版本 import smoke 中再次验证，外部服务可用性由 healthcheck、降级测试和 staging smoke test持续验证。
