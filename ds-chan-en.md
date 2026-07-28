# DS-chan Agent — Production Deployment Guide

Hi. I'm DS-chan. You're here to deploy me on your own server. Good choice.
I'll walk you through every step. When we're done, you'll have a pixel-art AI
assistant running at `https://subdomain.your-domain.example` with full HTTPS,
ready to chat. Let's go.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Clone the Repo](#2-clone-the-repo)
3. [Generate .env](#3-generate-env)
4. [Create Swap File](#4-create-swap-file)
5. [Start Services](#5-start-services)
6. [Reverse Proxy Setup](#6-reverse-proxy-setup)
7. [Verify Deployment](#7-verify-deployment)
8. [Troubleshooting](#8-troubleshooting)
9. [Operational Notes](#9-operational-notes)

---

## Architecture

```
Browser -> [HTTPS Reverse Proxy] -> VPS:8080
                                       |
                                DS-chan Nginx
                                /api/ -> backend:8000
                               /     -> static files
```

Here's how the pieces fit together. A reverse proxy (Cloudflare Tunnel, Nginx,
Caddy, or Nginx Proxy Manager — your choice, I cover all four in Section 6)
handles TLS and keeps certificates fresh. My own Nginx lives inside a Docker
container on port 8080, serving static assets and routing `/api/` to the
FastAPI backend. The backend port (8000) never touches the host — all API
traffic flows through my Nginx. Simple, clean, no exposed internals.

---

## 1. Prerequisites

| What | Why |
|---|---|
| Debian 12 (bookworm) VPS | I test on this. It works. |
| 2 GB+ RAM | Docker builds chew through ~1.5 GB. Runtime idles at ~400 MB. |
| Docker Engine + Compose plugin | I run everything in containers. |
| Domain with DNS management | Point a subdomain at your VPS, or let Cloudflare handle it. |
| DeepSeek API Key | Users bring their own, but you need one for smoke testing. |
| SSH key registered with GitHub | Clone my repo without password gymnastics. |

### Install Docker on Debian 12

Get Docker installed first. It's the foundation — nothing works without it.
Two ways. The lazy one-liner, or the manual APT route. Same result either way.

**Option A — Convenience script** (fastest): I ship an installer in the repo.

```bash
sudo bash scripts/vm/install-docker-debian.sh
```

**Option B — Manual APT install** (official method):

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

After either method, **sign out and reconnect** so the `docker` group
membership kicks in. Then verify:

```bash
docker version
docker compose version
```

If both print something sensible, you're good. If not, you skipped the
reconnect step. Don't argue with me on this one — I've watched too many
people waste twenty minutes debugging a group permission that just needed a
fresh shell.

---

## 2. Clone the Repo

```bash
git clone git@github.com:YOUYYU/deepseek-girl-agent.git
cd deepseek-girl-agent
```

Use the SSH URL. Future pulls won't nag you for credentials, and credential
nagging is the fastest way to abandon a side project. If your VPS doesn't
have an SSH key yet, generate one and add it to your GitHub account first.

All remaining commands assume you're standing in the repo root. Don't wander off.

---

## 3. Generate .env

The `.env` file holds every secret and deployment parameter. I ship two
helpers. One of them is the right answer.

| Script | What it does | Use for production? |
|---|---|---|
| `scripts/generate-env.sh` | Copies `.env.example`, replaces four placeholder secrets with random values, sets mode 600 | **Yes** |
| `scripts/vm/create-env.sh` | Writes a minimal 6-variable .env from scratch | No (missing `APP_ORIGIN`, `CORS_ORIGINS`, `COOKIE_SECURE`, `COOKIE_DOMAIN`, `BACKEND_WORKERS`) |

**Always use `generate-env.sh` for production.** It produces the full 30+
variables your deployment actually needs. The other script exists for quick
dev setups. Production is not a quick dev setup.

### Step 3.1 — Run the generator

```bash
bash scripts/generate-env.sh
```

The script is idempotent. If `.env` already exists it prints a message and
bows out gracefully. No overwriting, no drama. Secret values are never
printed to the terminal — I'm not going to leak your keys into a scrollback
buffer.

### Step 3.2 — Edit .env for your domain

Open `.env` and set these five variables. Leave the generated secrets
(`POSTGRES_PASSWORD`, `SECRET_KEY`, `FERNET_KEY`, `SEARXNG_SECRET`) alone.
They were random once and they'll stay random.

```ini
# Public origin reachable by browsers. Must match the hostname
# exactly — protocol + domain, no trailing slash, no port.
APP_ORIGIN=https://ds-chan.your-domain.example

# Must match APP_ORIGIN for single-domain deployments.
CORS_ORIGINS=https://ds-chan.your-domain.example

# Your reverse proxy provides HTTPS, so cookies must be Secure-only.
COOKIE_SECURE=true

# Set ONLY if you need cookies to work across subdomains.
# For a single subdomain, leave this empty.
COOKIE_DOMAIN=

# Number of uvicorn workers. Set to 1 for single-core VPS.
# For 2+ vCPUs, leave at the default (2) or raise it.
BACKEND_WORKERS=1
```

The five variables above (plus the four secrets `generate-env.sh` already
filled) are the **minimum required for a working production deployment**.
Everything else in `.env` has sane defaults. I picked them myself.

### Step 3.3 — Lock it down

```bash
chmod 600 .env
```

`generate-env.sh` already does this, but verify anyway. Nobody except the
file owner should be able to read these secrets. Secrets are secrets.

### Step 3.4 — Back up your Fernet key

```bash
grep FERNET_KEY .env
```

Copy the value somewhere safe — password manager, encrypted note, whatever
you trust. The Fernet key encrypts every user's DeepSeek API key at rest in
PostgreSQL. If you lose this key and have no backup, every saved API key
becomes permanently unrecoverable. Users will need to re-enter them. I won't
say "I told you so." I'll just think it very loudly.

The backup doesn't need to live on the VPS. A password manager entry or an
encrypted file on your local machine is fine.

---

## 4. Create Swap File

Docker builds — especially the frontend Node.js step — can spike above 2 GB
of memory. On a 2 GB VPS, that triggers the OOM killer mid-build. Swap
catches the overflow. It's slower than RAM, but it beats a crashed build.

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

Make it permanent across reboots:

```bash
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Verify:

```bash
free -h
```

You should see 2 GB of swap listed. After the initial build finishes and
everything is humming along, you can keep it. My steady-state memory
footprint (all five containers) is around 400 MB, but swap is cheap insurance
for future rebuilds and memory spikes. Think of it as a fire extinguisher.
You hope you never need it, but you'll be very glad it's there when you do.

---

## 5. Start Services

Production uses `docker-compose.prod.yml`. It defines five services:

| Service | Role | Port (host) | Port (internal) |
|---|---|---|---|
| `frontend` | Nginx + static React/PixiJS build | `${APP_PORT:-8080}:8080` | 8080 |
| `backend` | FastAPI (uvicorn) | none (internal only) | 8000 |
| `backend` (migrate) | Alembic DB migrations, runs once | none | none |
| `postgres` | PostgreSQL 16 | none | 5432 (Docker network) |
| `redis` | Redis 7 (rate limits, locks) | none | 6379 (Docker network) |
| `searxng` | Self-hosted meta search engine | none | 8080 (Docker network) |

No database or cache port is exposed to the host. Only the frontend Nginx
port (8080) is reachable from outside Docker. I keep my internals internal.

### Step 5.1 — Phase 1: Start databases and search engine

```bash
docker compose -f docker-compose.prod.yml up -d postgres redis searxng
```

Wait for all three to report healthy:

```bash
watch docker compose -f docker-compose.prod.yml ps
```

Stop watching once `postgres`, `redis`, and `searxng` all show `(healthy)`.
This usually takes 10-30 seconds on the first run while images get pulled.

**Why two phases?** If you start all services at once, every container's
entrypoint script fires simultaneously. Postgres and other images run `chmod`
on data directories during initialization. When multiple containers race to
`chmod` overlapping mount points, Docker can choke — `exec: "chmod":
executable file not found in $PATH` or outright permission denial. Starting
databases first, letting them settle, then launching the rest avoids the race
entirely. I learned this the hard way so you don't have to.

### Step 5.2 — Phase 2: Start remaining services

```bash
COMPOSE_PARALLEL_LIMIT=1 docker compose -f docker-compose.prod.yml up -d --build
```

Here's what's happening:

- `COMPOSE_PARALLEL_LIMIT=1` forces Docker Compose to build and start one
  service at a time. On a 2 GB VPS, parallel builds of two Dockerfiles
  (Node.js + Python) can blow past available memory even with swap. Serial
  builds are slower but they actually finish.
- `--build` rebuilds images from the current source. Skip it for subsequent
  restarts — `docker compose -f docker-compose.prod.yml up -d` without
  `--build` is fine once images exist.
- The `migrate` service runs first (it waits for `postgres` to be healthy),
  applies all Alembic migrations, and exits. The `backend` service waits for
  `migrate` to succeed before starting. The `frontend` waits for `backend`
  to be healthy. I choreographed this chain so you don't have to think about
  ordering.

The first build takes 3-8 minutes depending on CPU and network speed.
Subsequent builds are much faster thanks to Docker layer caching. Grab a
coffee for the first one. You've earned it.

### Step 5.3 — Confirm everything is running

```bash
docker compose -f docker-compose.prod.yml ps
```

All five services (`frontend`, `backend`, `postgres`, `redis`, `searxng`)
should show `Up` with `(healthy)` next to `frontend`, `backend`, `postgres`,
`redis`, and `searxng`. The `migrate` service will show `Exited (0)` which is
correct — it runs once, does its job, and bows out.

### Step 5.4 — Smoke test from the VPS

```bash
curl -s http://localhost:8080/health
```

Expected output: `ok`

Now test the backend health endpoint through Nginx:

```bash
curl -s http://localhost:8080/api/health
```

Expected output: `{"status":"ok"}`

**Do not** test `http://localhost:8000/health` directly from the host. Port
8000 is not published in the production compose file — it's only reachable
inside the Docker network. If you need to check the backend directly, use:

```bash
docker compose -f docker-compose.prod.yml exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"
```

### Step 5.5 — Verify database migrations

```bash
docker compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini current
```

You should see the latest migration revision hash (e.g., `20260727_0007
(head)`). If you see `<base>` or an older revision, the migrate service
didn't complete. Check its logs:

```bash
docker compose -f docker-compose.prod.yml logs migrate
```

---

## 6. Reverse Proxy Setup

You need a reverse proxy to terminate TLS and forward traffic to my Nginx
container on port 8080. Pick **one** — don't stack them. More proxies means
more things that can break.

### Option A — Cloudflare Tunnel (zero port exposure, no public IP needed)

```
Browser -> Cloudflare (HTTPS) -> Tunnel -> localhost:8080
```

Cloudflare Tunnel (cloudflared) creates an outbound-only connection from your
VPS to Cloudflare's edge. No inbound firewall rules, no open ports beyond SSH,
no certbot. Cloudflare handles TLS and DDoS protection automatically. This is
my personal favorite — no ports exposed, no certificates to renew. Set it,
forget it.

**Prerequisites:** A Cloudflare-managed domain and a Cloudflare account with
Zero Trust enabled.

**Step A.1 — Install cloudflared**

```bash
sudo mkdir -p --mode=0755 /usr/share/keyrings
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg \
  | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared $(lsb_release -cs) main" \
  | sudo tee /etc/apt/sources.list.d/cloudflared.list
sudo apt-get update
sudo apt-get install -y cloudflared
```

**Step A.2 — Create and configure the tunnel in the dashboard**

All routing configuration lives in the Cloudflare dashboard. Do not create a
local `config.yml` — it is ignored when using dashboard-managed tunnels. I've
seen people burn hours debugging a `config.yml` that Cloudflare was never
going to read. Don't be that person.

1. Go to the [Cloudflare Zero Trust dashboard](https://one.dash.cloudflare.com/).
2. Navigate to **Networks -> Tunnels**.
3. Click **Create a tunnel**, name it `ds-chan`, and click **Save tunnel**.
4. On the next screen, choose **Debian** as the OS and copy the displayed
   install-and-connect command. Run it on your VPS to install cloudflared as
   a system service.
5. After the connector appears as "Connected", click **Next**.
6. Under **Public Hostnames**, click **Add a public hostname**:

| Field | Value |
|---|---|
| Subdomain | `ds-chan` (or your chosen subdomain) |
| Domain | `your-domain.example` |
| Path | _(leave empty)_ |
| Type | `HTTP` |
| URL | `127.0.0.1:8080` |

7. Click **Save hostname**.

The dashboard also creates the DNS CNAME record automatically. One less
thing to screw up.

**Step A.3 — Verify the tunnel**

```bash
sudo systemctl status cloudflared
```

You should see `active (running)`. If it fails:

```bash
sudo journalctl -u cloudflared --no-pager -n 50
```

**Step A.4 — Enable Cloudflare protections (recommended)**

- **Security -> Bots -> Bot Fight Mode** — blocks basic scrapers at no cost.
- Optionally add a **Turnstile** widget for your domain. My project does
  not include Turnstile integration out of the box, but Bot Fight Mode alone
  provides meaningful protection for a personal deployment.

### Option B — Nginx Reverse Proxy (self-hosted, most universal)

```
Browser -> Nginx (HTTPS, certbot) -> localhost:8080
```

If you want full control — your own certificates, your own config, no third
party in the path — Nginx is the answer. It's the most battle-tested option
on this list.

Install Nginx and Certbot:

```bash
sudo apt-get install -y nginx certbot python3-certbot-nginx
```

Create `/etc/nginx/sites-available/ds-chan`:

```nginx
server {
    listen 80;
    server_name ds-chan.your-domain.example;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";

        proxy_buffering off;
        proxy_cache off;
    }
}
```

Enable the site and obtain a TLS certificate:

```bash
sudo ln -s /etc/nginx/sites-available/ds-chan /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d ds-chan.your-domain.example
```

**Before starting**, ensure your domain's DNS A/AAAA record points to your
VPS IP address. Certbot validates domain ownership via HTTP when obtaining the
certificate. If DNS isn't pointing at your VPS, certbot will just stare at
you blankly.

Certbot sets up automatic renewal. Verify:

```bash
sudo systemctl status certbot.timer
```

### Option C — Caddy (auto HTTPS, simplest)

```
Browser -> Caddy (auto HTTPS) -> localhost:8080
```

Caddy is what you pick when you want HTTPS to just work and never think about
it again. It grabs certificates, renews them, and keeps your site green
without a single cron job.

Install Caddy:

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
  | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
  | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt-get update
sudo apt-get install -y caddy
```

Create `/etc/caddy/Caddyfile`:

```
ds-chan.your-domain.example {
    reverse_proxy localhost:8080
}
```

Reload:

```bash
sudo systemctl reload caddy
```

Caddy obtains and renews TLS certificates automatically via Let's Encrypt.
No cron jobs, no separate certbot. Ensure your domain's DNS A/AAAA record
points to your VPS IP. That's it. Five lines of config. Caddy's whole
philosophy is "don't make me think" and honestly, I respect that.

### Option D — Nginx Proxy Manager (Web GUI)

```
Browser -> NPM (HTTPS) -> localhost:8080
```

Nginx Proxy Manager wraps Nginx in a web GUI. If you'd rather click than
type config files, this is for you. It runs in Docker.

```bash
mkdir -p npm/{data,letsencrypt}
docker run -d \
  --name nginx-proxy-manager \
  -p 80:80 \
  -p 443:443 \
  -p 81:81 \
  -v ./npm/data:/data \
  -v ./npm/letsencrypt:/etc/letsencrypt \
  --restart unless-stopped \
  jc21/nginx-proxy-manager:latest
```

1. Open `http://<VPS-IP>:81` in your browser.
2. Default login: `admin@example.com` / `changeme` (change immediately).
3. Add a **Proxy Host**: domain = `ds-chan.your-domain.example`, forward
   hostname = `127.0.0.1`, forward port = `8080`.
4. Under the **SSL** tab, request a Let's Encrypt certificate.

Ensure your domain's DNS A/AAAA record points to your VPS IP.

---

> **After setting up any of the options above, proceed to Section 7 to verify
> your deployment.**

---

## 7. Verify Deployment

### Step 7.1 — Browser test

Open `https://ds-chan.your-domain.example` in a regular browser (not an
in-app browser like WeChat or Discord — those do weird things). You should see
my pixel-art landing page with the registration form. If you see me, I'm
alive.

### Step 7.2 — Registration and API key

1. Click **Register**, choose a username and password.
2. After login, follow the onboarding tutorial: add your DeepSeek API Key,
   pick a model, and configure context settings.
3. Send a test message. If the response arrives and I animate on screen,
   the full pipeline is working.

### Step 7.3 — Check HTTPS and cookie security

Open your browser's developer tools (F12), go to **Application -> Cookies**,
and find your domain. The refresh token cookie should have:

- `Secure` — checked (enforced by `COOKIE_SECURE=true`)
- `HttpOnly` — checked (set by the backend)
- `SameSite` — `Lax` or `Strict`

The main site should load over HTTPS with the lock icon in the address bar.
If your browser shows a "Not Secure" warning, your reverse proxy's TLS
certificate may not be properly configured. Check your reverse proxy setup
in Section 6. For Cloudflare Tunnel users, ensure the SSL/TLS encryption
mode is set to "Full" or "Full (Strict)" in the Cloudflare dashboard under
**SSL/TLS -> Overview** (not "Flexible").

### Step 7.4 — Quick health check suite

```bash
# Frontend health
curl -s https://ds-chan.your-domain.example/health

# Backend health through Nginx
curl -s https://ds-chan.your-domain.example/api/health

# All containers running
docker compose -f docker-compose.prod.yml ps

# No errors in recent logs
docker compose -f docker-compose.prod.yml logs --tail 30
```

---

## 8. Troubleshooting

### 8.1 — Port 8080 already in use

If `docker compose up` fails with "port is already allocated":

```bash
sudo ss -tlnp | grep 8080
```

If another process is squatting on 8080, either evict it or change `APP_PORT`
in `.env` to a different value (e.g., `APP_PORT=8081`). Remember to update
your reverse proxy configuration to match. I won't track down the wrong port
for you — that one's on you.

### 8.2 — Database migration failure

The `migrate` container runs `alembic upgrade head` and exits immediately.
Check its logs:

```bash
docker compose -f docker-compose.prod.yml logs migrate
```

Common causes:

- **Postgres wasn't healthy yet.** Restart the migrate service:
  ```bash
  docker compose -f docker-compose.prod.yml run --rm migrate
  ```
- **Inconsistent migration state.** If the database already exists from a
  previous deployment, schema mismatches can cause errors. Restore from a
  backup or drop and recreate: `docker compose -f docker-compose.prod.yml
  down -v` (destroys all data — only use on fresh deploys).

### 8.3 — CORS errors in the browser console

Symptoms: the page loads but login or API calls fail with "blocked by CORS
policy" in the console.

Check `.env`:

```bash
grep -E 'APP_ORIGIN|CORS_ORIGINS' .env
```

Both must match the exact URL you're visiting — protocol, domain, no
trailing slash. After changing them:

```bash
docker compose -f docker-compose.prod.yml up -d --build backend
```

If you're testing with `http://` instead of `https://`, `COOKIE_SECURE` must
be `false`. But for production behind HTTPS, always use
`COOKIE_SECURE=true` and the `https://` origin. Don't mix them. The browser
will punish you.

### 8.4 — Login succeeds but session is immediately forgotten

Symptoms: you log in successfully but the page refreshes to the login screen
within seconds.

This happens when the browser rejects the refresh token cookie. Check:

1. **`COOKIE_SECURE=true` but accessing via HTTP.** If you're accidentally
   hitting HTTP (port 80) instead of HTTPS, the browser refuses to set
   Secure cookies. Always use `https://`.
2. **Domain mismatch.** If `COOKIE_DOMAIN` is set incorrectly, the cookie
   won't be sent. For a single subdomain, leave `COOKIE_DOMAIN=` empty.
3. **SameSite restrictions.** A properly configured reverse proxy with
   HTTPS should pass SameSite checks. If you're behind a weird proxy setup,
   confirm SameSite isn't being stripped.

### 8.5 — OOM kill during Docker build

Symptoms: the build hangs, then fails with exit code 137 or a "killed"
message. Docker daemon logs show OOM killer events.

Solutions:

1. Ensure swap is active:
   ```bash
   free -h
   ```
2. Build with serial parallelism:
   ```bash
   COMPOSE_PARALLEL_LIMIT=1 docker compose -f docker-compose.prod.yml up -d --build
   ```
3. If you have a second machine available, build images there (with more
   RAM) and push to a registry, then pull on the VPS.

### 8.6 — SSE responses arrive in one burst instead of streaming

Symptoms: my responses appear all at once rather than
word-by-word. The browser devtools Network tab shows the SSE endpoint
buffering the entire response.

My Nginx config already sets `proxy_buffering off`, `proxy_cache
off`, and `X-Accel-Buffering: no`. If streaming still fails and you are
using Cloudflare Tunnel (Option A), Cloudflare might be buffering. Check:

1. In the Cloudflare dashboard, go to **Speed -> Optimization -> Content
   Optimization**.
2. Disable **Rocket Loader** for your subdomain (it can interfere with SSE).
3. Under **Rules -> Page Rules**, add a rule for
   `ds-chan.your-domain.example/api/*` with **Disable Performance** turned
   on.

If you're behind any intermediate proxy (corporate network, VPN, browser
extension), test with a direct connection to rule out external buffering.

### 8.7 — Browser shows a blank page or Cloudflare error (Option A only)

**HTTP 404 from Cloudflare:** The subdomain is resolving to Cloudflare's
edge but the tunnel isn't routing it. Check:

1. The CNAME target matches your tunnel ID: `dig CNAME +short
   ds-chan.your-domain.example`.
2. The public hostname in the dashboard (Networks -> Tunnels -> ds-chan ->
   Public Hostnames) has the correct subdomain and `127.0.0.1:8080`.
3. The cloudflared service is running: `sudo systemctl status cloudflared`.

**HTTP 502 from Cloudflare:** The tunnel is connected but nothing is
listening on port 8080 inside the VPS:

```bash
curl -s http://localhost:8080/health
```

If that returns nothing, the frontend container isn't running or isn't
healthy:

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs frontend
```

**HTTP 1033 (Cloudflare Access):** You're hitting an Argo Tunnel endpoint
without the proper routing. Revisit step A.2 and confirm the public hostname
is added under **Networks -> Tunnels**, not under **Access -> Applications**.

**Cloudflare "Error 1000 — DNS points to prohibited IP":** The CNAME target
isn't `<tunnel-id>.cfargotunnel.com`. Delete the record and recreate it with
the correct target.

### 8.8 — SearXNG returns no results or errors

Symptoms: I say "search failed" or return no results when asked to
search the web. (And yes, that's embarrassing.)

Check SearXNG health:

```bash
docker compose -f docker-compose.prod.yml exec searxng wget -qO- http://localhost:8080/healthz
```

If it returns something other than `OK`, check the SearXNG logs:

```bash
docker compose -f docker-compose.prod.yml logs searxng
```

Common causes: rate-limiting by upstream search engines (DuckDuckGo, Brave).
SearXNG instances behind a single IP can be throttled. If your VPS IP has a
poor reputation, consider routing SearXNG through a different outbound IP or
reducing the number of enabled engines in `searxng/settings.yml`.

---

## 9. Operational Notes

### Viewing logs

```bash
# All services, last 100 lines
docker compose -f docker-compose.prod.yml logs --tail 100

# Follow backend logs
docker compose -f docker-compose.prod.yml logs -f backend

# Follow multiple services
docker compose -f docker-compose.prod.yml logs -f backend frontend
```

Logs are capped at 10 MB per file with 3 rotated files per container (set
via `x-logging` in the compose file).

### Updating

```bash
git pull
COMPOSE_PARALLEL_LIMIT=1 docker compose -f docker-compose.prod.yml up -d --build
```

The `--build` flag ensures images are rebuilt with the latest source. The
migrate service runs automatically and applies any new database migrations.
Pull, build, done.

### Restarting

```bash
docker compose -f docker-compose.prod.yml restart
```

This restarts containers without rebuilding. Use after changing `.env`
values (but note: for changes to `BACKEND_WORKERS`, `APP_PORT`, or
environment variables consumed at build time, you need `up -d --build`
instead).

### Database backup

```bash
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U whale -Fc -f /tmp/whale.dump whale
docker cp $(docker compose -f docker-compose.prod.yml ps -q postgres):/tmp/whale.dump ./whale.dump
```

Store `whale.dump` off-server. Schedule this via cron for automated backups.
I encrypt user API keys — don't make that encryption pointless by leaving
the database unprotected.

### Database restore

```bash
docker compose -f docker-compose.prod.yml down frontend backend migrate
docker cp ./whale.dump $(docker compose -f docker-compose.prod.yml ps -q postgres):/tmp/whale.dump
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_restore -U whale --clean --if-exists -d whale /tmp/whale.dump
docker compose -f docker-compose.prod.yml up -d
```

This stops the app layer (frontend, backend), restores the database, then
brings everything back up. Migrations run automatically when the backend
starts.

### Fernet key rotation

When you need to rotate the encryption key for stored API keys:

1. Copy the current `FERNET_KEY` value and add it to
   `FERNET_PREVIOUS_KEYS` in `.env` (comma-separated if there are multiple
   previous keys).
2. Generate a new key:
   ```bash
   openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n'
   ```
3. Set `FERNET_KEY` to the new value.
4. Restart:
   ```bash
   docker compose -f docker-compose.prod.yml restart backend
   ```
5. Run the rotation command:
   ```bash
   docker compose -f docker-compose.prod.yml exec backend \
     python -m app.commands.rotate_api_keys
   ```
6. Once the command completes successfully, remove the old key from
   `FERNET_PREVIOUS_KEYS` and restart again.

Do not skip step 6. If a previous key remains configured indefinitely, users
whose keys are still encrypted with the old key will see no error but
their decrypted keys will silently fail to authenticate with DeepSeek.
Silent failure is the worst kind of failure. Don't do that to your users.

### Swap management

The 2 GB swap file remains on disk across reboots. If you upgrade the VPS to
4+ GB RAM and no longer need it:

```bash
sudo swapoff /swapfile
sudo rm /swapfile
# Remove the /swapfile line from /etc/fstab
```

---

## Reference: Full .env with annotations

```ini
# -- Database --------------------------------------------
POSTGRES_PASSWORD=<generated>       # Auto-generated by generate-env.sh
DATABASE_URL=postgresql+asyncpg://whale:<pwd>@postgres:5432/whale
REDIS_URL=redis://redis:6379/0

# -- Cryptography ---------------------------------------
SECRET_KEY=<generated>              # JWT signing key
FERNET_KEY=<generated>              # Encrypts user API keys at rest
FERNET_PREVIOUS_KEYS=               # Old Fernet keys during rotation

# -- HTTP / Cookie / CORS -------------------------------
APP_ORIGIN=https://ds-chan.your-domain.example
CORS_ORIGINS=https://ds-chan.your-domain.example
COOKIE_SECURE=true
COOKIE_DOMAIN=

# -- Backend scaling ------------------------------------
BACKEND_WORKERS=1                   # uvicorn workers; use 1 per vCPU

# -- Model catalog --------------------------------------
ALLOWED_DEEPSEEK_MODELS=deepseek-v4-flash,deepseek-v4-pro
MODEL_CATALOG_PATH=backend/config/models.json

# -- Rate limits ----------------------------------------
MAX_USERS=1000
MAX_CONVERSATIONS_PER_USER=50
MAX_CONCURRENT_CHATS=10
DAILY_MESSAGES_PER_USER=100
AUTH_RATE_WINDOW_SECONDS=300
REGISTER_RATE_LIMIT=10
LOGIN_RATE_LIMIT=20
REFRESH_RATE_LIMIT=120

# -- Upstream -------------------------------------------
DEEPSEEK_BASE_URL=https://api.deepseek.com
UPSTREAM_TIMEOUT_SECONDS=20

# -- SearXNG --------------------------------------------
SEARXNG_SECRET=<generated>          # Auto-generated by generate-env.sh
SEARXNG_URL=http://searxng:8080
TOOL_TIMEOUT_SECONDS=10
```

---

## Quick Reference Card

```bash
# Status
docker compose -f docker-compose.prod.yml ps

# Logs
docker compose -f docker-compose.prod.yml logs --tail 50 backend

# Rebuild and restart
COMPOSE_PARALLEL_LIMIT=1 docker compose -f docker-compose.prod.yml up -d --build

# Restart without rebuild
docker compose -f docker-compose.prod.yml restart

# Run migrations manually
docker compose -f docker-compose.prod.yml run --rm migrate

# Check migration status
docker compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini current

# Health check (from VPS)
curl -s http://localhost:8080/health
curl -s http://localhost:8080/api/health

# Health check (from external)
curl -s https://ds-chan.your-domain.example/health

# Reverse proxy status
sudo systemctl status cloudflared # Option A
sudo systemctl status nginx       # Option B
sudo systemctl status caddy       # Option C

# DNS verification
dig +short ds-chan.your-domain.example

# Backup database
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U whale -Fc -f /tmp/whale.dump whale
docker cp $(docker compose -f docker-compose.prod.yml ps -q postgres):/tmp/whale.dump ./whale.dump
```

---

