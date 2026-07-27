# 第三方声明

本项目代码采用 MIT License。以下清单概述直接依赖和运行服务；完整、精确的传递依赖版本以 `pnpm-lock.yaml`、`backend/uv.lock` 和容器镜像 digest 为准，分发者应保留各组件附带的许可证文本。

## 前端

| 组件 | 用途 | 主要许可 |
| --- | --- | --- |
| React / React DOM | UI | MIT |
| PixiJS | 像素角色渲染 | MIT |
| Zustand | 状态管理 | MIT |
| React Markdown / remark-gfm | Markdown 渲染 | MIT |
| Tailwind CSS | CSS 工具链 | MIT |
| Lucide | 图标 | ISC |
| Vite / Vitest | 构建与测试 | MIT |
| Playwright | 浏览器测试 | Apache-2.0 |

## 后端

| 组件 | 用途 | 主要许可 |
| --- | --- | --- |
| FastAPI / Starlette | HTTP API | MIT / BSD-3-Clause |
| LangChain / LangGraph | Agent、middleware、checkpoint | MIT |
| SQLAlchemy / Alembic | 数据访问与迁移 | MIT |
| Uvicorn | ASGI 服务 | BSD-3-Clause |
| Pydantic | 数据校验 | MIT |
| HTTPX | HTTP 客户端 | BSD-3-Clause |
| Cryptography | Fernet 加密 | Apache-2.0 OR BSD-3-Clause |
| psycopg / asyncpg | PostgreSQL 客户端 | LGPL-3.0 / Apache-2.0 |
| Ruff / uv | 工具链 | MIT / Apache-2.0 OR MIT |

## 容器与外部服务

| 组件或服务 | 说明 |
| --- | --- |
| PostgreSQL | PostgreSQL License |
| Redis 7 | 镜像版本适用 RSALv2 / SSPLv1；部署者应确认其使用场景 |
| SearXNG | AGPL-3.0-or-later；本仓库通过独立容器使用 |
| Nginx | BSD-2-Clause |
| Node.js | MIT |
| Python | PSF License |
| DeepSeek API | 外部托管 API，受 DeepSeek 服务条款与隐私政策约束 |
| Open-Meteo | 外部天气与地理编码 API；数据来源和署名要求以其当前条款为准 |

`frontend/public/sprites` 中实际加载的 DS酱 PNG 是本项目专用角色素材，没有运行时下载第三方像素包。除另有说明外，项目所有者将随仓库提供的专用素材纳入本仓库 MIT 授权；参考图本身不随仓库分发。

本文件不是法律意见。升级依赖或镜像时，应重新检查上游许可证和服务条款。
