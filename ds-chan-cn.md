# DS酱 Agent 生产部署教程

> 适用环境：Debian 12 VPS（2GB+ RAM），通过反向代理对外提供服务。推荐使用 Cloudflare Tunnel，也支持 Nginx、Caddy 或 Nginx Proxy Manager。
> 这份教程是我亲手写的——从头到尾按顺序来，照着走，出问题来找我。跳了会炸，然后你还得回来找我，何必呢。

---

## 目录

1. [准备条件](#1-准备条件)
2. [克隆仓库](#2-克隆仓库)
3. [生成 .env](#3-生成-env)
4. [创建 Swap](#4-创建-swap)
5. [启动服务](#5-启动服务)
6. [反向代理配置](#6-反向代理配置)
7. [验证部署](#7-验证部署)
8. [故障排查](#8-故障排查)

---

## 1. 准备条件

在开始之前，把这六件事搞定——少一件后面都可能卡住。别急，一个一个来。

| 条件 | 说明 |
| --- | --- |
| Debian 12（Bookworm） | 推荐 x86_64，2GB+ RAM，建议 2 vCore 及以上 |
| Docker Engine 26+ | 含 Docker Compose plugin（`docker compose` 而非 `docker-compose`） |
| 一个域名 | 建议由 Cloudflare 管理（选项 A 必需）；其他反向代理方案可使用任意域名 |
| Cloudflare Zero Trust 权限 | 仅选项 A（Cloudflare Tunnel）需要，选项 B/C/D 不需要 |
| DeepSeek API Key | 注册并获取：https://platform.deepseek.com/api_keys |
| GitHub SSH Key | 用于 `git clone` 私有仓库；确保 `~/.ssh/config` 已配置 |
| 系统已更新 | `apt update && apt upgrade -y` 已完成 |

### 1.1 安装 Docker

先把 Docker 装好，这是地基——没它后面全白搭。仓库里放了现成的安装脚本，一行搞定：

```bash
sudo bash scripts/vm/install-docker-debian.sh
```

脚本跑完后**退出登录重新连接**，让 docker 组成员身份生效。然后验证：

```bash
docker version
docker compose version
```

如果你偏好手动安装——也行，步骤都在这里：

```bash
# 卸载旧版本
for pkg in docker.io docker-doc docker-compose podman-docker containerd runc; do
    apt-get remove -y $pkg 2>/dev/null || true
done

# 安装 Docker 官方仓库
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
  https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

验证安装：

```bash
docker --version          # Docker version 27.x+
docker compose version    # Docker Compose version v2.x+
```

把当前用户加入 docker 组，省得以后每次都敲 sudo：

```bash
usermod -aG docker $USER
# 退出登录重新连接后生效
```

### 1.2 检查资源

内存够不够、磁盘够不够——现在看一眼，比构建到一半被系统杀掉要舒服得多：

```bash
free -h          # 确认 ≥ 2GB RAM
df -h /          # 确认磁盘空间 ≥ 10GB 可用
nproc            # 确认 vCore 数量
```

如果你的 VPS 只有 1 vCore 或 1GB RAM，务必完成第 4 节的 Swap 创建和第 5.1 节的单线程构建配置。这是硬性要求，不是"建议"。

---

## 2. 克隆仓库

用 SSH 克隆，省得以后每次 pull 都输密码——你的手会感谢我的。

### 2.1 配置 GitHub SSH（如果尚未配置）

```bash
# 检查是否已有 SSH Key
ls -la ~/.ssh/id_ed25519*

# 如果没有，生成新 Key
ssh-keygen -t ed25519 -C "your-email@example.com" -f ~/.ssh/id_ed25519 -N ""

# 添加公钥到 GitHub
cat ~/.ssh/id_ed25519.pub
# 复制输出内容，粘贴到 https://github.com/settings/keys → New SSH Key
```

### 2.2 克隆仓库

```bash
# 确认 SSH Key 已加载并与 GitHub 配对成功
ssh -T git@github.com
# 预期输出: Hi <username>! You've successfully authenticated...

# 如果提示 "Permission denied"，检查：
# 1. 公钥是否已添加到 GitHub
# 2. ~/.ssh/config 中是否配置了正确的 Host

# 克隆仓库（使用 SSH 地址）
git clone git@github.com:YOUYYU/deepseek-girl-agent.git
cd deepseek-girl-agent
```

### 2.3 确认仓库完整性

克隆完了别急着跑，花三秒钟确认目录里这些关键文件都在：

```bash
ls docker-compose.prod.yml frontend/nginx.conf backend/Dockerfile scripts/generate-env.sh .env.example
```

三条命令快速检查仓库是否完整：

```bash
# 最新提交信息
git log -1 --oneline

# 是否有未跟踪的文件（应该只有 .gitignore 允许的文件）
git status

# 配置文件语法是否正确（可选，需安装 docker compose）
docker compose -f docker-compose.prod.yml config --quiet && echo "Compose file OK"
```

### 2.4 如果克隆 HTTPS 版本失败

如果你之前用了 HTTPS 克隆，后续 `git pull` 可能因为认证问题失败。把 remote 切换到 SSH：

```bash
git remote set-url origin git@github.com:YOUYYU/deepseek-girl-agent.git
git remote -v  # 验证
```

---

## 3. 生成 .env

.env 是我的配置文件心脏——里面的变量决定了服务跑在哪个域名、用什么协议、起几个 Worker。仓库里有个 `scripts/generate-env.sh`，专门帮你生成生产环境用的 `.env`。它会：

- 从 `.env.example` 复制模板
- 用 `openssl` 生成所有随机密钥
- 自动设置文件权限为 `600`（仅所有者可读）

**重要提醒**：仓库里有两个脚本：`generate-env.sh`（完整生成）和 `scripts/vm/create-env.sh`（最小化生成）。**用 `generate-env.sh`**，别在部署教程里跑 `create-env.sh`——它生成的缺东西。

### 3.1 运行生成脚本

```bash
bash scripts/generate-env.sh
```

输出应为：

```
Created .env with owner-only permissions. Secret values were not printed.
```

密钥不打印到终端——这是有意设计的，安全第一。

### 3.2 编辑 .env

生成完了还不能直接用，有五个变量必须亲手改。打开文件：

```bash
nano .env
```

**必须修改的 5 个变量：**

```ini
# 第 1 个：公网访问地址（你计划使用的完整域名，**不包含尾部斜杠**）
APP_ORIGIN=https://ds.example.com

# 第 2 个：CORS 允许的源（与 APP_ORIGIN 一致，逗号分隔可多个）
CORS_ORIGINS=https://ds.example.com

# 第 3 个：开启 Secure Cookie（通过 HTTPS 访问时必须为 true）
COOKIE_SECURE=true

# 第 4 个：Cookie 域名。单子域名部署请留空，仅跨子域共享 Cookie 时才填写
COOKIE_DOMAIN=

# 第 5 个：后端 Worker 数量（1 vCore VPS 必须设为 1）
BACKEND_WORKERS=1
```

完整的 `.env` 变量说明：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `POSTGRES_PASSWORD` | 自动生成 | PostgreSQL 数据库密码 |
| `SECRET_KEY` | 自动生成 | JWT 签名密钥 |
| `FERNET_KEY` | 自动生成 | API Key 加密密钥 |
| `FERNET_PREVIOUS_KEYS` | （空） | Key 轮换时才使用 |
| `SEARXNG_SECRET` | 自动生成 | SearXNG 内部密钥 |
| `APP_ORIGIN` | `http://localhost:8080` | **必须修改为生产域名** |
| `CORS_ORIGINS` | `http://localhost:5173` | **必须修改为生产域名** |
| `COOKIE_SECURE` | `false` | **必须改为 `true`** |
| `COOKIE_DOMAIN` | （空） | **单子域名留空即可** |
| `BACKEND_WORKERS` | `2` | **1 vCore VPS 必须改为 `1`** |
| `MAX_USERS` | `1000` | 按需调整 |
| `MAX_CONVERSATIONS_PER_USER` | `50` | 按需调整 |
| `DAILY_MESSAGES_PER_USER` | `100` | 按需调整 |
| `UPSTREAM_TIMEOUT_SECONDS` | `20` | DeepSeek API 超时时间 |
| `ALLOWED_DEEPSEEK_MODELS` | `deepseek-v4-flash,deepseek-v4-pro` | 白名单模型 |

### 3.3 确认权限并备份 FERNET_KEY

```bash
# 确认权限为 600
ls -la .env
# 输出: -rw------- 1 root root ... .env

# 备份 FERNET_KEY 到安全位置（丢失后无法解密用户 API Key）
grep FERNET_KEY .env | tee ~/ds-chan-fernet-backup.txt
```

**严重警告**：`FERNET_KEY` 是唯一能解密用户保存的 DeepSeek API Key 的凭证。丢了它，所有用户都得重新输入 Key——相信我，没人想经历那种局面。把它备份到安全位置（比如密码管理器），别只放在 VPS 上这一个副本。

---

## 4. 创建 Swap

Docker 构建阶段，frontend 服务要编译 React 应用——Node.js 构建时的内存消耗能轻松超过 1GB。如果你的 VPS 只有 2GB RAM，先创个 Swap 文件当保险，省得 OOM Killer 半路把构建进程给毙了。

```bash
# 创建 2GB Swap 文件
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile

# 写入 fstab 使重启后自动挂载
echo '/swapfile none swap sw 0 0' | tee -a /etc/fstab

# 验证
swapon --show
free -h
```

如果 `fallocate` 不可用（某些 VPS 的文件系统不支持），改用 `dd`：

```bash
dd if=/dev/zero of=/swapfile bs=1M count=2048
```

构建完了内存够用的话，保留 Swap 当长期保险也没坏处。如果确实想删：

```bash
swapoff /swapfile
rm /swapfile
# 同时从 /etc/fstab 中移除对应行
```

---

## 5. 启动服务

好了，地基打完了，该让我跑起来了。这个过程分两步——直接一步全拉在某些环境里会出竞态问题，所以我特意拆开的。哼，这都是踩过的坑。

### 5.1 低配 VPS 的额外配置

在低配 VPS（1-2 vCore，≤2GB RAM）上，构建前先设这两个环境变量，限制 Docker Compose 的并行构建规模：

```bash
export COMPOSE_PARALLEL_LIMIT=1
export DOCKER_BUILDKIT=1
```

`COMPOSE_PARALLEL_LIMIT=1` 强制串行构建各服务，避免多个 Dockerfile 同时编译时内存耗尽。

### 5.2 第一阶段：启动基础设施

**重要：必须分两阶段启动。** 直接跑 `docker compose -f docker-compose.prod.yml up -d --build` 一次性全拉，在某些环境下会报 `exec: "chmod"` 或类似的竞态错误。

**根因**：`migrate` 容器继承自 `backend` 镜像，其 `CMD` 在 `backend/Dockerfile` 中定义为 `uvicorn ...`（见第 66 行），但在 `docker-compose.prod.yml` 中被 override 为 `alembic -c backend/alembic.ini upgrade head`（见第 32 行）。一次性 `up -d` 全部服务时，Docker Compose 可能同时启动 `migrate` 和 `postgres`，而 `migrate` 的 `depends_on: postgres (service_healthy)` 条件还未来得及生效。结果是 `migrate` 在 `postgres` 就绪前就尝试连接数据库，导致迁移任务失败。

分两阶段启动的策略：
- 第一阶段：只启动无依赖的基础设施（postgres、redis、searxng），等健康检查通过
- 第二阶段：启动依赖基础设施的应用层服务（migrate → backend → frontend）

先启动数据库、缓存和搜索引擎：

```bash
docker compose -f docker-compose.prod.yml up -d postgres redis searxng
```

等它们全部进入健康状态。用这个命令持续观察：

```bash
# 实时刷新状态
watch -n 2 'docker compose -f docker-compose.prod.yml ps --format "table {{.Name}}\t{{.Status}}"'
```

确认 `postgres`、`redis`、`searxng` 的 `STATUS` 列显示 `healthy` 或 `Up`：

```
NAME                            STATUS
whale-girl-agent-postgres-1     Up 30 seconds (healthy)
whale-girl-agent-redis-1        Up 30 seconds (healthy)
whale-girl-agent-searxng-1      Up 30 seconds (healthy)
```

各服务首次启动的预期时间：

| 服务 | 首次启动健康就绪时间 |
| --- | --- |
| postgres | 5-10 秒（首次需要初始化数据库文件） |
| redis | 3-5 秒 |
| searxng | 10-20 秒（需要拉取镜像并初始化配置） |

如果任一服务卡在 `health: starting` 超过 60 秒，翻日志：

```bash
docker compose -f docker-compose.prod.yml logs postgres
docker compose -f docker-compose.prod.yml logs redis
docker compose -f docker-compose.prod.yml logs searxng
```

### 5.3 第二阶段：启动应用

基础设施就绪了，启动剩余服务。这一阶段 Docker Compose 会严格按照依赖链执行：

```
build frontend & backend → migrate（执行数据库迁移）
  → migrate 成功后 → backend（启动 FastAPI）
    → backend 健康检查通过 → frontend（启动 Nginx）
```

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

这个命令的执行过程：

1. **构建阶段**（首次或 `--build` 时执行）：
   - 构建 `frontend` 镜像：Node.js 24 Alpine 编译 React 应用 → 产物复制到 `nginx:1.27-alpine` 镜像。这一步是内存大户，Node.js 构建时峰值可能到 1-1.5GB。
   - 构建 `backend` 镜像：Python 3.13-slim → `uv sync` 安装所有 Python 依赖。这一步内存占用可控，约 200-400MB。

2. **迁移阶段**（每次启动都执行）：
   - `migrate` 容器运行 `alembic upgrade head`，将数据库 schema 迁移到最新版本。
   - `migrate` 容器是一次性的，完成后自动退出（status 显示 `Exited (0)`）。

3. **应用启动阶段**：
   - `backend` 在 `migrate` 成功退出后启动，运行 uvicorn。
   - `backend` 进入 `healthy` 后，`frontend` 启动 Nginx。

首次构建预计 3-10 分钟，看 VPS 的 CPU、网络和磁盘给不给力。后续更新（代码变了但 Dockerfile 没变）利用 Docker 的层缓存，通常 30-90 秒就完事。

构建过程中可以开另一个终端看实时进度：

```bash
docker compose -f docker-compose.prod.yml logs -f
```

### 5.4 启动后检查

等所有服务稳定下来：

```bash
docker compose -f docker-compose.prod.yml ps
```

期望输出——注意 `migrate` 的 `Exited (0)` 是正常的，它就是个一次性任务：

```
NAME                            STATUS
whale-girl-agent-postgres-1     Up (healthy)
whale-girl-agent-redis-1        Up (healthy)
whale-girl-agent-searxng-1      Up (healthy)
whale-girl-agent-migrate-1      Exited (0)     ← 正常！迁移容器完成即退出
whale-girl-agent-backend-1      Up (healthy)
whale-girl-agent-frontend-1     Up (healthy)
```

如果 `migrate` 的 `STATUS` 为 `Exited (1)` 或其他非零状态码，说明数据库迁移失败，请跳到第 8.2 节排查。

### 5.5 服务端口说明

| 服务 | 容器端口 | 宿主机端口 | 说明 |
| --- | --- | --- | --- |
| frontend (Nginx) | 8080 | 8080 | 静态文件 + `/api/` 反向代理到 backend |
| backend (uvicorn) | 8000 | 不暴露 | 仅通过 Docker 内部网络访问 |
| postgres | 5432 | 不暴露 | 数据库 |
| redis | 6379 | 不暴露 | 缓存 |
| searxng | 8080 | 不暴露 | 搜索引擎（容器内部端口） |

注意：`backend` 和 `postgres` 的端口**不对外暴露**。所有外部流量必须经过 `frontend`（Nginx:8080），再由 Nginx 反向代理到 `backend:8000`。这一层我已经在 Nginx 配置里帮你处理好了。

---

## 6. 反向代理配置

到这一步，我已经在 VPS 本地跑起来了——但外面的人还访问不了。需要一个反向代理把外部 HTTPS 流量转发到本地 Nginx（端口 8080）。我的 `frontend` 容器已经内置完整的 Nginx 配置（静态文件 + `/api/` 反向代理 + SSE 缓冲关闭），反向代理只需要把流量原样转发到 `127.0.0.1:8080`，不用在反向代理层做额外处理。

四种方案选一个。如果你的域名在 Cloudflare 管，选项 A 是我的首选——零端口暴露，自动 HTTPS，还自带 DDoS 防护。选项 B/C/D 适合喜欢自托管的朋友。

### 6.1 选项 A：Cloudflare Tunnel（零端口暴露，无需公网 IP）

```
浏览器 → Cloudflare (HTTPS + Turnstile) → Cloudflare Tunnel → VPS:8080 (DS酱 Nginx)
```

Cloudflare Tunnel 在 VPS 和 Cloudflare 边缘节点之间建一条加密隧道，VPS 不用暴露任何端口到公网。Cloudflare 自动处理 HTTPS 终止和证书续期，同时支持 Turnstile 人机验证和 Bot Fight Mode。

#### 6.1.1 安装 cloudflared

在 VPS 上安装 Cloudflare Tunnel 客户端：

```bash
# 添加 Cloudflare 官方 apt 仓库
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg | tee /usr/share/keyrings/cloudflare-main.gpg > /dev/null
echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared $(. /etc/os-release && echo "$VERSION_CODENAME") main" \
  | tee /etc/apt/sources.list.d/cloudflared.list > /dev/null

apt-get update
apt-get install -y cloudflared
```

验证安装：

```bash
cloudflared --version
# 期望: cloudflared version 2025.x.x
```

#### 6.1.2 登录 Cloudflare 并授权 Tunnel

首次使用需要把 cloudflared 跟你的 Cloudflare 账号关联：

```bash
cloudflared tunnel login
```

这会输出一个 URL。在浏览器里打开，选你的域名，点授权。成功后会生成 `~/.cloudflared/cert.pem` 证书文件。

这一步只需要执行一次——之后创建的所有 Tunnel 都会用同一个凭证。

#### 6.1.3 在 Cloudflare Zero Trust Dashboard 创建 Tunnel

**关键原则**：Tunnel 路由必须在 Cloudflare Dashboard 中配置，别用本地 `config.yml` 文件。如果你在 Dashboard 里建了 Tunnel，然后本地写了个 `config.yml` 加 `ingress` 规则，Dashboard 管理的 Tunnel 会**完全忽略**本地的 `ingress` 配置。所有路由规则必须以 "Public Hostname" 的形式在 Dashboard → Networks → Tunnels 中添加。

操作步骤：

1. 登录 [Cloudflare Zero Trust Dashboard](https://one.dash.cloudflare.com/)
2. 左侧导航：**Networks** → **Tunnels**
3. 点击 **Create a tunnel** 按钮
4. 输入 Tunnel 名称（比如 `ds-chan`），点击 **Save tunnel**
5. 选择你的操作系统/环境为 **Docker**（或 **Debian**，取决于你打算怎么运行 cloudflared）
6. 你会看到一个安装命令。如果选 Docker，命令类似：

   ```bash
   docker run cloudflare/cloudflared:latest tunnel --no-autoupdate run \
     --token eyJh...<很长的 token 字符串>
   ```

   如果选 Debian，命令类似：

   ```bash
   sudo cloudflared service install eyJh...<很长的 token 字符串>
   ```

   **务必复制并保存这个 token**，别关页面。

#### 6.1.4 添加公开路由（Public Hostname）

在 Tunnel 创建完成页面（或 Tunnels 列表里找到你的 Tunnel 点进去）：

1. 切换到 **Public Hostname** 标签页
2. 点击 **Add a public hostname**
3. 填写以下字段：

   | 字段 | 值 | 说明 |
   | --- | --- | --- |
   | **Subdomain** | `ds` | 你想要的子域名前缀 |
   | **Domain** | `example.com` | 你的 Cloudflare 托管域名（下拉菜单选择） |
   | **Path** | *留空* | 不要填写 |
   | **Type** | `HTTP` | 选择 HTTP（非 HTTPS） |
   | **URL** | `127.0.0.1:8080` | VPS 本地地址 + 前端 Nginx 端口 |

4. 点击 **Save hostname**

这就完成了一条路由：`https://ds.example.com` → CF Tunnel → VPS 本地的 `127.0.0.1:8080`。

**为什么 URL 写 `127.0.0.1:8080` 而不是 `localhost:8080`？** 在某些 VPS 环境中，`localhost` 可能解析为 IPv6 地址 `::1`，而 Nginx 只监听了 IPv4 的 `0.0.0.0:8080`，导致连接失败。写 `127.0.0.1` 明确指定 IPv4，更稳。

#### 6.1.5 配置 DNS CNAME

添加公开路由后，Cloudflare 会为你的子域名自动创建一条 DNS 记录。在 Cloudflare DNS 管理面板里确认一下：

1. 进入 Cloudflare Dashboard → 你的域名 → **DNS** → **Records**
2. 确认存在一条 `CNAME` 记录：

   | Type | Name | Target | Proxy Status |
   | --- | --- | --- | --- |
   | CNAME | `ds` | `<tunnel-id>.cfargotunnel.com` | Proxied（橙色云朵） |

**极度重要**：DNS CNAME 的 target 必须与 Tunnel ID 完全一致。用 `dig` 验证：

```bash
dig CNAME +short ds.example.com
# 应该输出类似: abcd1234-5678-90ef-ghij-klmnopqrstuv.cfargotunnel.com
```

这个 `<tunnel-id>` 必须和 VPS 上 `cloudflared` 进程连接到的 Tunnel ID 一致。如果 Dashboard 里建了多个 Tunnel，确保 DNS 指向的是你实际在 VPS 上跑的那个——别指错了。

#### 6.1.6 在 VPS 上启动 cloudflared

回到 VPS，用第 6.1.3 步复制的 token 启动 cloudflared。推荐 Docker 方式，方便管理：

```bash
docker run -d \
  --name cloudflared \
  --restart unless-stopped \
  cloudflare/cloudflared:latest \
  tunnel --no-autoupdate run \
  --token <your-tunnel-token>
```

如果不想多跑一个 Docker 容器，也可以走 systemd 路线：

```bash
cloudflared service install <your-tunnel-token>
systemctl enable cloudflared
systemctl start cloudflared
systemctl status cloudflared
```

验证 Tunnel 状态：

```bash
# Docker 方式
docker logs cloudflared

# systemd 方式
cloudflared tunnel info
```

输出里包含 `Registered tunnel connection` 或 `INF Connection registered`，就说明 Tunnel 连上了。

#### 6.1.7 安全加固（可选）

在 Cloudflare Dashboard 里，还可以给域名加几道安全锁：

- **Security** → **Bots** → **Bot Fight Mode**（开启）
- **Security** → **Settings** → 手动配置 WAF 规则

Turnstile 需要通过 Cloudflare Dashboard 创建 site key 和 secret key 后在前端集成。如果需要限制注册页面的人机验证，参考 Cloudflare Turnstile 官方文档。

### 6.2 选项 B：Nginx 反向代理（自托管，最通用）

如果你有自己的 SSL 证书，或者偏好传统的自托管方案，在 VPS 上装个 Nginx 当反向代理。稳，而且完全在你掌控之中。

```
浏览器 → Nginx (HTTPS, certbot) → localhost:8080 (DS酱 Nginx)
```

**安装 Nginx 并配置站点：**

```bash
apt-get install -y nginx certbot python3-certbot-nginx
```

创建站点配置文件 `/etc/nginx/sites-available/ds-chan`：

```nginx
server {
    listen 443 ssl http2;
    server_name ds.example.com;

    ssl_certificate     /etc/letsencrypt/live/ds.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/ds.example.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_buffering off;
    }
}
```

启用站点并申请证书：

```bash
ln -s /etc/nginx/sites-available/ds-chan /etc/nginx/sites-enabled/
certbot --nginx -d ds.example.com
systemctl reload nginx
```

**关键**：`proxy_buffering off` 确保 SSE 流式响应不被缓冲——关了这个，我的回复才能一个字一个字往外蹦，而不是憋到最后一次性全吐出来。

### 6.3 选项 C：Caddy（自动 HTTPS，最省事）

Caddy 自动申请和续期 Let's Encrypt 证书，配置文件短得令人感动。

```
浏览器 → Caddy (自动 HTTPS) → localhost:8080 (DS酱 Nginx)
```

**安装 Caddy：**

```bash
apt-get install -y debian-keyring debian-archive-keyring apt-transport-https
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/caddy-stable-archive-keyring.gpg] https://dl.cloudsmith.io/public/caddy/stable/deb/debian any-version main" \
  | tee /etc/apt/sources.list.d/caddy-stable.list
apt-get update
apt-get install -y caddy
```

**编辑 Caddyfile**（`/etc/caddy/Caddyfile`）：

```caddy
ds.example.com {
    reverse_proxy localhost:8080
}
```

重载 Caddy：

```bash
systemctl reload caddy
```

Caddy 会自动为 `ds.example.com` 申请 HTTPS 证书——就这两行，什么都不用多干。

### 6.4 选项 D：Nginx Proxy Manager（Web GUI）

喜欢在网页上点点鼠标而不是敲配置文件？Nginx Proxy Manager (NPM) 是你的朋友。

```
浏览器 → NPM (HTTPS) → localhost:8080 (DS酱 Nginx)
```

NPM 通过 Docker 部署，提供 Web 界面管理代理规则和 SSL 证书。部署步骤参见 [NPM 官方文档](https://nginxproxymanager.com/guide/)。

在 NPM 中添加一条 Proxy Host：

- **Domain Names**：`ds.example.com`
- **Forward Hostname / IP**：`127.0.0.1`
- **Forward Port**：`8080`
- **SSL**：通过 NPM 的 SSL 标签页申请 Let's Encrypt 证书

**注意**：如果你 VPS 上已经跑了 NPM，直接用就行，不用再装 Nginx。但要确保 NPM 没开响应缓冲——开了的话我的流式回复会被吞掉。

---

## 7. 验证部署

部署完不算完，跑通才叫完。从内到外三层验证：容器内部 → VPS 宿主机 → 外网浏览器。

### 7.1 容器内部健康检查

```bash
# 1. 所有服务状态一览
docker compose -f docker-compose.prod.yml ps
# 期望: backend 和 frontend 显示 (healthy)

# 2. 前端 Nginx 健康端点（容器内部）
docker compose -f docker-compose.prod.yml exec frontend wget -qO- http://127.0.0.1:8080/health
# 期望输出: ok

# 3. 后端 FastAPI 健康端点
# 重要：端口 8000 不对外暴露，必须在 backend 容器内部执行
docker compose -f docker-compose.prod.yml exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health', timeout=4).read().decode())"
# 期望输出类似: {"status":"ok"}

# 4. 验证 /api/ 代理链路（frontend Nginx → backend）
docker compose -f docker-compose.prod.yml exec frontend wget -qO- http://127.0.0.1:8080/api/ | head -c 200
# 应该返回 FastAPI 的 JSON 响应，包含 API 文档路径，非空

# 5. 数据库迁移确认
docker compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini current
# 期望输出: 包含当前迁移版本号（十六进制字符串），不是 "None" 也不是空

# 6. SearXNG 连通性
docker compose -f docker-compose.prod.yml exec backend wget -qO- http://searxng:8080/healthz
# 期望: 返回健康状态信息

# 7. 数据库连接测试
docker compose -f docker-compose.prod.yml exec backend python -c "
import asyncpg, asyncio, os
async def test():
    conn = await asyncpg.connect(os.environ['DATABASE_URL'])
    print('PostgreSQL:', await conn.fetchval('SELECT version()'))
    await conn.close()
asyncio.run(test())
"
# 期望输出: PostgreSQL: PostgreSQL 16.x ...

# 8. Redis 连接测试
docker compose -f docker-compose.prod.yml exec backend python -c "
import redis, os
r = redis.from_url(os.environ['REDIS_URL'])
print('Redis:', r.ping())
"
# 期望输出: Redis: True
```

如果第 4 步（`/api/` 代理）返回空或 Nginx 404，说明 Nginx 的 `proxy_pass http://backend:8000;` 没能连上 backend 容器。检查 backend 容器是否健康、Docker 内部 DNS（`backend` 主机名）是否可解析。

### 7.2 VPS 宿主机验证

前端 Nginx 的 8080 端口已绑定到宿主机（`ports: "${APP_PORT:-8080}:8080"`），可以直接从 VPS 本地测试：

```bash
# 宿主机直接访问 Nginx 健康端点
curl -s http://127.0.0.1:8080/health
# 期望: ok

# 确认首页可访问（返回 200）
curl -s -o /dev/null -w "HTTP %{http_code}, size: %{size_download} bytes\n" http://127.0.0.1:8080/
# 期望: HTTP 200, size: (数千字节，不是 0)
# 如果返回 0 字节，检查 Nginx 是否正确构建并复制了 dist 目录

# 验证 API 代理
curl -s http://127.0.0.1:8080/api/ | python3 -m json.tool | head -5
# 期望: 格式良好的 JSON
```

### 7.3 cloudflared Tunnel 连通性验证（仅选项 A）

选了选项 A 的话，在验证外网访问前先确认 cloudflared 和 Tunnel 没掉链子：

```bash
# Docker 方式
docker logs cloudflared 2>&1 | tail -5
# 期望看到: "Registered tunnel connection" 或 "INF Connection registered"

# systemd 方式
systemctl status cloudflared
# 期望: active (running)
```

Tunnel 状态在 Cloudflare Dashboard 也能看：Zero Trust → Networks → Tunnels → 你的 Tunnel → Status 应该显示绿色 "HEALTHY" 指示灯。

### 7.4 外网浏览器验证

在浏览器里访问你的域名：

```
https://ds.example.com
```

逐项验证：

1. **HTTPS 正常**：浏览器地址栏显示绿色锁图标，证书由你的反向代理签发（CF Tunnel 用户会看到 `Cloudflare Inc` 签发的证书）
2. **页面加载**：我的像素形象完整显示，无白屏、无 JavaScript 报错
3. **注册功能**：可以正常注册新账号（用户名和密码随便填）
4. **登录保持**：登录后刷新页面，没被踢出去（Cookie 正常工作）
5. **API Key 配置**：在设置页面输入 DeepSeek API Key，保存后不报错
6. **模型对话**：发第一条消息，DeepSeek 正常回复，而且文字是一个字一个字流式蹦出来的，不是一次性刷屏
7. **SSE 正常**：打开浏览器开发者工具（F12）→ Network 标签 → 筛选 `chat/stream`，确认 Content-Type 为 `text/event-stream`

### 7.5 HTTP 安全头验证

用浏览器开发者工具（F12 → Network）检查任意请求的响应头：

- `Content-Security-Policy` 头存在（由 Nginx `add_header` 注入）
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- SSE 连接（`/api/chat/stream`）的响应头包含 `X-Accel-Buffering: no`

验证 Cookie 安全性（Application → Cookies → `refresh_token`）：

- `HttpOnly` 应为 `true`
- `Secure` 应为 `true`（如果缺失，回到 `.env` 确认 `COOKIE_SECURE=true` 并重启）
- `SameSite` 应为 `Lax` 或 `Strict`

### 7.6 部署完成检查清单

正式投入使用之前，对着这个清单逐项过一遍——我是认真的：

| # | 检查项 | 验证方法 |
| --- | --- | --- |
| 1 | `.env` 权限为 `600` | `ls -la .env` |
| 2 | `FERNET_KEY` 已备份 | 确认已保存到密码管理器 |
| 3 | `APP_ORIGIN` 匹配实际域名 | 与浏览器地址栏对比 |
| 4 | `COOKIE_SECURE=true` | `grep COOKIE_SECURE .env` |
| 5 | `BACKEND_WORKERS=1`（低配 VPS） | `grep BACKEND_WORKERS .env` |
| 6 | 所有容器 healthy | `docker compose -f docker-compose.prod.yml ps` |
| 7 | Swap 已激活 | `swapon --show` |
| 8 | cloudflared 运行中（仅选项 A） | `docker logs cloudflared --tail 5` 或 `systemctl status cloudflared` |
| 9 | DNS CNAME target 正确 | `dig CNAME +short ds.example.com` |
| 10 | Cloudflare Tunnel 状态 HEALTHY（仅选项 A） | Zero Trust Dashboard → Tunnels |
| 11 | HTTPS 绿色锁 | 浏览器访问 |
| 12 | Cookie Secure 属性存在 | DevTools → Application → Cookies |
| 13 | SSE 流式回复正常 | 发送消息观察逐字输出 |
| 14 | 注册/登录流程可用 | 完整走一遍注册→登录→对话流程 |

---

## 8. 故障排查

出事了？别慌，到我这里来。下面是我见过的最常见的问题，按症状分类，对症下药。

### 8.1 端口冲突：8080 已被占用

**症状**：`docker compose up` 报错 `port is already allocated` 或前端容器起不来。

**原因**：宿主机上已经有别的进程占了 8080 端口。

**解决**：

```bash
# 查看是谁占用了 8080
ss -tlnp | grep 8080

# 如果是其他 Docker 容器
docker ps --filter "publish=8080"

# 修改 .env 中的 APP_PORT 变量（例如改为 8088）
# 同时也要更新反向代理的转发地址：Cloudflare Tunnel 的 Public Hostname URL、
# Nginx/Caddy 的 proxy_pass 目标端口等，均需改为新的端口号
```

### 8.2 数据库迁移失败

**症状**：`migrate` 容器非正常退出（exit code 非 0），`backend` 起不来。

**排查**：

```bash
# 查看迁移容器日志
docker compose -f docker-compose.prod.yml logs migrate

# 常见原因 1：第一阶段未完成
# postgres 还未健康时 migrate 就启动了。必须等 postgres 先 healthy 再启动第二阶段。

# 常见原因 2：数据库已存在旧表结构
# 如果是升级部署，可手动运行迁移
docker compose -f docker-compose.prod.yml run --rm migrate

# 常见原因 3：POSTGRES_PASSWORD 不匹配
# 如果 .env 在 postgres 首次启动后修改了密码，postgres 容器内已经初始化了旧密码。
# 解决：删除数据卷重新初始化（注意：这将永久删除所有数据！）
docker compose -f docker-compose.prod.yml down -v
# 然后重新 docker compose up -d
```

### 8.3 CORS 错误

**症状**：浏览器控制台报 `Access-Control-Allow-Origin` 错误，前端调不动 API。

**原因**：`.env` 里的 `CORS_ORIGINS` 跟浏览器实际访问的域名不匹配。

**排查**：

1. 确认浏览器地址栏的完整 URL（含协议，如 `https://ds.example.com`）
2. 确认 `.env` 里 `CORS_ORIGINS` 完全一致，尾部没有 `/`
3. 如果有多个域名同时访问（如 `www.example.com` 和 `example.com`），用逗号隔开：

   ```ini
   CORS_ORIGINS=https://ds.example.com,https://www.example.com
   ```

4. 改完 `.env` 后重启服务：

   ```bash
   docker compose -f docker-compose.prod.yml up -d --force-recreate backend frontend
   ```

### 8.4 Cookie / 登录状态不持久

**症状**：页面能打开，但登录后刷新就掉了——被踢回登录页。

**排查**：

1. 检查 `COOKIE_SECURE=true` 有没有设。走 HTTPS 访问的话（Cloudflare Tunnel、Nginx + certbot、Caddy 都提供 HTTPS），Cookie 必须带 `Secure` 属性，否则浏览器直接拒收。

2. 检查 `APP_ORIGIN` 跟浏览器地址是否一致（含协议、不含尾部斜杠）：

   ```ini
   APP_ORIGIN=https://ds.example.com  # 正确
   APP_ORIGIN=http://ds.example.com   # 错误：协议不匹配
   APP_ORIGIN=https://ds.example.com/ # 错误：尾部斜杠
   ```

3. 如果 Cookie 被浏览器拦截，检查 `SameSite` 属性。默认是 `lax`，如果你的域名和 API 在不同子域，可能需要调整。

### 8.5 OOM（内存不足）导致构建失败

**症状**：`docker compose up --build` 过程中进程被 `Killed`，尤其在 `frontend` 构建阶段（Node.js 编译 React 时胃口最大）。

**排查**：

```bash
# 查看系统日志确认是否为 OOM Killer
dmesg | grep -i "out of memory"
dmesg | grep -i "oom"
```

**解决**：

1. 确认 Swap 已创建并激活（见第 4 节）：

   ```bash
   swapon --show
   free -h
   ```

2. 设置串行构建：

   ```bash
   export COMPOSE_PARALLEL_LIMIT=1
   ```

3. 如果还失败，手动单独构建 `frontend`：

   ```bash
   docker compose -f docker-compose.prod.yml build --no-cache frontend
   ```

4. 终极方案：在内存大的机器上构建，导出镜像传到 VPS 再加载：

   ```bash
   # 在高配机器上
   docker compose -f docker-compose.prod.yml build
   docker save -o ds-chan-images.tar $(docker compose -f docker-compose.prod.yml images -q)
   scp ds-chan-images.tar user@vps:~/

   # 在 VPS 上
   docker load -i ds-chan-images.tar
   docker compose -f docker-compose.prod.yml up -d
   ```

### 8.6 SSE 流式响应一次性全部到达

**症状**：模型回复不是逐字出现，而是一次性刷出来。在 DeepSeek 的思考模式（reasoning）或长回复场景中尤其明显。

**原因**：响应缓冲没关干净。前端的 Nginx 已经配了 `proxy_buffering off` 和 `X-Accel-Buffering: no`，但如果中间还有别的代理层（比如 Cloudflare），得确保那一层也没缓冲。

**排查**：

1. 确认前端 Nginx 的反向代理配置：

   ```bash
   docker compose -f docker-compose.prod.yml exec frontend cat /etc/nginx/conf.d/default.conf | grep -A2 buffering
   # 应该看到 proxy_buffering off;
   ```

2. Cloudflare 默认不缓冲 SSE，但如果开启了某些性能优化功能，可以为这个子域名关掉 **Rocket Loader** 或 **Mirage**，或者给 `/api/chat/*` 路径创建一个 **Cache Level: Bypass** 的 Page Rule。

3. 如果用了 Cloudflare 的 **Rocket Loader** 或 **Mirage** 功能，对 SSE 路径关闭。

### 8.7 404 或 1033 错误（Cloudflare Tunnel 回源诊断，仅选项 A）

**症状**：访问域名时出现 Cloudflare 错误页面，错误代码为 `1033`、`502`、`504` 或 `404`。

**Cloudflare 错误代码含义**：

| 错误码 | 含义 | 最常见原因 |
| --- | --- | --- |
| `1033` | Argo Tunnel 错误 | cloudflared 未运行或 Tunnel 配置错误 |
| `502` | Bad Gateway | cloudflared 正在运行但无法连接到 `127.0.0.1:8080` |
| `504` | Gateway Timeout | cloudflared 连接到了 VPS，但 Nginx 未及时响应 |
| `404` | Not Found | DNS CNAME 配置错误或路由未匹配 |

**排查流程**：

```bash
# Step 1: cloudflared 是否在运行
docker ps --filter ancestor=cloudflare/cloudflared
# 或 systemctl status cloudflared

# Step 2: cloudflared 日志
docker logs cloudflared 2>&1 | tail -20
# 确认包含 "Registered tunnel connection"

# Step 3: Nginx 是否在 VPS 本地可访问
curl -s http://127.0.0.1:8080/health

# Step 4: DNS CNAME 是否正确
dig CNAME +short ds.example.com
# 必须输出 <tunnel-id>.cfargotunnel.com

# Step 5: Cloudflare Dashboard Tunnels 页面
# 确认 Tunnel Status 显示 "HEALTHY"
# 确认 Public Hostname 路由配置存在且 URL 为 127.0.0.1:8080
```

**如果 1033 持续出现**：最可能的情况是 DNS CNAME target 跟 VPS 上跑 cloudflared 的 Tunnel ID 对不上。去 Cloudflare Dashboard Tunnels 页面找到正确的 Tunnel ID，然后更新 DNS CNAME 记录。

### 8.8 构建时 "ERROR: failed to solve" 或网络超时

**症状**：Docker 构建时拉取镜像或下载依赖失败。

**解决**：

```bash
# 清理 Docker 构建缓存
docker builder prune -f

# 如果镜像拉取超时，配置 Docker 镜像加速器
# 编辑 /etc/docker/daemon.json
{
  "registry-mirrors": ["https://mirror.gcr.io"]
}
systemctl restart docker

# 如果是 npm/pip 依赖下载慢，构建时设置代理环境变量
export HTTP_PROXY=http://your-proxy:port
export HTTPS_PROXY=http://your-proxy:port
docker compose -f docker-compose.prod.yml build --build-arg HTTP_PROXY --build-arg HTTPS_PROXY --no-cache
```

### 8.9 快速诊断命令汇总

出问题不知道从哪下手？先把这套命令跑一遍，日志不会骗人：

```bash
# 整体状态
docker compose -f docker-compose.prod.yml ps -a

# 容器健康状况
docker compose -f docker-compose.prod.yml ps --format "table {{.Name}}\t{{.Status}}"

# 各服务日志（最近 50 行）
docker compose -f docker-compose.prod.yml logs --tail 50

# 数据库连通性
docker compose -f docker-compose.prod.yml exec backend python -c "import asyncpg, asyncio; asyncio.run(asyncpg.connect(dsn='postgresql://whale:$(echo \$POSTGRES_PASSWORD)@postgres:5432/whale')); print('OK')"

# Redis 连通性
docker compose -f docker-compose.prod.yml exec backend python -c "import redis; r=redis.from_url('redis://redis:6379/0'); print(r.ping())"

# SearXNG 连通性
docker compose -f docker-compose.prod.yml exec backend wget -qO- http://searxng:8080/healthz

# cloudflared 状态
docker logs cloudflared --tail 10
```

---

## 附录 A：日常运维命令

我已经跑起来了——下面是日常维护的常用命令。收藏这一页就够了。

### 更新代码

```bash
cd deepseek-girl-agent
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

### 查看日志

```bash
# 所有服务
docker compose -f docker-compose.prod.yml logs -f --tail 100

# 只看后端
docker compose -f docker-compose.prod.yml logs -f backend

# 只看前端
docker compose -f docker-compose.prod.yml logs -f frontend
```

### 重启服务

```bash
# 重启所有
docker compose -f docker-compose.prod.yml restart

# 只重启后端（修改配置后）
docker compose -f docker-compose.prod.yml up -d --force-recreate backend
```

### 数据库备份

```bash
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U whale -Fc -f /tmp/whale.dump whale
docker cp $(docker ps --filter "ancestor=public.ecr.aws/docker/library/postgres:16-alpine" --format "{{.Names}}" | head -1):/tmp/whale.dump ./whale.dump
```

把 `whale.dump` 存到 VPS 之外的安全位置。建议用 cron 定时备份——数据丢了可没后悔药。

### 数据库恢复

```bash
# 先停止应用层
docker compose -f docker-compose.prod.yml down frontend backend migrate

# 将备份文件复制到 postgres 容器
docker cp ./whale.dump $(docker compose -f docker-compose.prod.yml ps -q postgres):/tmp/whale.dump

# 恢复数据库
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_restore -U whale --clean --if-exists -d whale /tmp/whale.dump

# 重新启动所有服务（迁移会自动执行）
docker compose -f docker-compose.prod.yml up -d
```

### Fernet 密钥轮换

当需要轮换加密用户 API Key 的 Fernet 密钥时：

1. 将当前 `FERNET_KEY` 的值复制并添加到 `.env` 中的 `FERNET_PREVIOUS_KEYS`（多个值用逗号分隔）
2. 生成新密钥：
   ```bash
   openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n'
   ```
3. 将 `FERNET_KEY` 设置为新密钥值
4. 重启 backend：
   ```bash
   docker compose -f docker-compose.prod.yml restart backend
   ```
5. 运行轮换命令：
   ```bash
   docker compose -f docker-compose.prod.yml exec backend \
     python -m app.commands.rotate_api_keys
   ```
6. 命令成功完成后，从 `FERNET_PREVIOUS_KEYS` 中移除旧密钥，再次重启 backend

**注意**：别跳过第 6 步。旧密钥长期留在 `FERNET_PREVIOUS_KEYS` 里，用旧密钥加密的 API Key 看起来"能解密"——但解出来的值是错的，DeepSeek 认证会静默失败，你连报错都看不到。

### 停止服务

```bash
# 停止所有容器（保留数据卷）
docker compose -f docker-compose.prod.yml down

# 停止所有容器并删除数据卷（永久删除所有数据！）
docker compose -f docker-compose.prod.yml down -v
```

---

## 附录 B：反向代理方案对比

第 6 节给了四种方案，做的事都一样：把外部 HTTPS 流量原样转发到 `127.0.0.1:8080`。选哪个看你的偏好：

| 方案 | 优点 | 适用场景 |
| --- | --- | --- |
| Cloudflare Tunnel | 零端口暴露、自动 HTTPS、DDoS 防护 | 域名在 Cloudflare 管理 |
| Nginx + certbot | 最通用、可控性最强 | 已有自己的证书或偏好传统方案 |
| Caddy | 自动 HTTPS、配置最短 | 追求极简配置 |
| Nginx Proxy Manager | Web GUI 管理 | 偏好图形界面、多站点管理 |

不管选哪个，我的 `frontend` 容器已经内置完整的 Nginx 配置（静态文件 + `/api/` 反向代理 + SSE 缓冲关闭 + CSP 安全头），外部反向代理只需要把流量转发到 `127.0.0.1:8080`。多一层代理就多一层出问题的概率——所以**别在反向代理和我的前端 Nginx 之间再加额外的代理层**。

---

## 附录 C：Cloudflare 安全加固建议

以下可选但强烈推荐的安全措施：

1. **开启 Bot Fight Mode**（Cloudflare Dashboard → Security → Bots）
2. **对 `/api/auth/register` 路径设置 Rate Limiting Rule**（建议每 IP 每分钟 5 次）
3. **IP Access Rules**：如果你有固定 IP，可以把后台路径限制为你的 IP
4. **定期轮换 FERNET_KEY**（参照 README 中"迁移、备份与恢复"章节）
5. **监控 Tunnel 健康状态**：在 Cloudflare Zero Trust → Tunnels 页面查看连接状态

---

> 部署完了。最后一件小事：把 `.env` 里的 `FERNET_KEY` 备份到密码管理器，`.env` 文件本身移到 VPS 用户目录之外的安全位置（比如仅 root 可读）。丢了 `FERNET_KEY`，所有已保存的 DeepSeek API Key 都没法解密——到那时候来找我，我也只能摊手。

