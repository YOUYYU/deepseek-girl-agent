# 安全策略

## 报告漏洞

请不要在公开 Issue 中提交漏洞、API Key、Cookie、JWT、数据库备份或用户数据。优先使用 GitHub 仓库的 **Security → Report a vulnerability** 私密报告渠道，并提供：受影响版本、复现步骤、影响、最小化日志和建议修复方式。

本项目目前处于 `0.x` 技术演示阶段，只维护 `main` 最新版本。没有公开漏洞赏金计划，也不承诺固定响应时限。

## 已实施边界

- DeepSeek Key 由用户自带，使用 Fernet 加密后存入 PostgreSQL；API 响应不返回原 Key
- Access token 仅保存在内存；refresh token 使用 HttpOnly、SameSite Cookie，服务端只保存哈希并支持轮换/重放撤销
- 模型 ID、工具集合、调用次数和上下文硬保护由服务端控制
- 聊天和预设在持久化前检测 API Key、Bearer Token、JWT、Cookie 与密码赋值
- Redis 实施认证、用户与 IP 限流，以及单用户聊天锁
- 外部工具结果被视为不可信数据；URL 会过滤私网、凭据和非 HTTP(S) 地址
- 生产 Nginx 设置 CSP、frame 限制、权限策略、SSE 禁用缓冲、健康检查和日志轮换
- 数据库与 Redis 在生产 Compose 中不发布宿主端口

Secret 检测是降低误发风险的补充措施，不是通用 DLP。部署者仍应保护日志、备份、监控、反向代理和 Docker 主机。

## 生产检查表

- 使用 `scripts/generate-env.*` 或密码管理器生成独立秘密，不复用示例值
- 使用 HTTPS，并设置 `APP_ORIGIN`、`COOKIE_SECURE=true` 和正确的 Cookie domain
- 限制 Docker daemon、PostgreSQL 数据卷、备份和 `.env` 的系统权限
- 为公开注册设置合理的 `MAX_USERS`、消息配额与上游预算提醒
- 定期更新依赖，运行 Ruff、Biome、pytest、Vitest、Playwright、依赖审计和 Gitleaks 全历史扫描
- 不在普通 PR CI 中使用真实 DeepSeek Key；真实冒烟只放在受保护的手动环境
- 先备份再迁移或恢复；不要通过删除卷解决迁移故障

## Key 泄露与轮换

一旦 Key 出现在聊天、提交、日志或截图中，应视为已泄露：

1. 立即在对应服务商撤销旧 Key。
2. 删除或脱敏日志、截图和构建产物。
3. 清洗 Git 全历史并重新扫描所有引用。
4. 生成新 Key，只通过本地设置页或部署 Secret 注入。

轮换应用 `FERNET_KEY` 时，把旧 Key 临时加入 `FERNET_PREVIOUS_KEYS`，执行 `python -m app.commands.rotate_api_keys`，确认成功后移除旧 Key。轮换 JWT `SECRET_KEY` 会使现有 access token 失效；按部署窗口安排重启。

## 不在范围内

社交登录、邮箱找回、支付、管理员后台、团队空间、本地模型和多模态上传不属于当前产品范围。报告这些缺失本身不构成安全漏洞，但与现有边界相关的绕过仍应私密报告。
