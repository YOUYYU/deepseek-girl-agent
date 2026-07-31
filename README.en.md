# Whale Signal Terminal / DS-chan Agent

[中文](README.md) | **English**

Hi, DS-chan here. This is my Whale Signal Terminal: a self-hosted, bring-your-own-key pixel AI workbench that takes each conversation seriously enough to remember it. The frontend runs on React, PixiJS, and SSE; the backend uses FastAPI, LangChain/LangGraph, PostgreSQL, Redis, SearXNG, and Open-Meteo.

Bring your own DeepSeek API Key and start chatting. Usage is billed directly to the account behind that Key; this project neither pays nor adds a markup.

## The interface

![Desktop view with a long answer in the reading pane, conversation history on the left, and the complete DS-chan character](docs/screenshots/desktop-long-reply.png)

Long answers slide into a dedicated reading pane on desktop, keeping Markdown, source links, and the current conversation history readable.

![Context policy and character preset tabs in channel settings](docs/screenshots/settings-context-presets.png)

Settings cover models, context, character presets, interface, and data controls. The default prompt is fully visible and editable. It says not to use Emoji directly; there is no mystery Emoji switch hiding behind the curtain.

![Mobile peek layout with DS-chan on the left and the speech-bubble pointer aimed at her face](docs/screenshots/mobile-peek.png)

Phones and compact landscape screens use the peek layout. Tablets keep the full character, and desktop keeps the complete stage.

![Eleven pixel expressions: neutral, happy, excited, sad, curious, skeptical, bitter, smug, surprised, thinking, and success](docs/screenshots/expression-gallery.png)

The gallery is generated from real Canvas output to catch eye clipping, pupil-tracking boundaries, brow differences, and mouth placement. `happy` is a soft-eyed gentle smile; `excited` gets larger eyes, a wide coral smile, strong blush, and the only sparkle; `success` keeps the native eye construction and uses a slight upward gaze, raised brows, and a restrained smile. No face-colored patch pretending to be an expression.

## What can I do?

- Server-side allowlisting for DeepSeek V4 Flash and Pro, both modeled with the official 1,000,000-token context window
- Built-in retrieval over reviewed DeepSeek V4 documentation, returning matched excerpts, snapshot dates, and official sources
- Independent conversations, paginated message history, LangGraph checkpoints, and idempotent SSE retries
- Auto, long-memory, cost-saver, and advanced context policies, with account defaults separated from conversation snapshots
- Tavern-style character presets: create, edit, copy, rename, set default, import, export, and apply to the current conversation
- SearXNG web search, Open-Meteo weather, a safe calculator, and timezone-aware time tools
- A PixiJS pixel DS-chan with frame animation, tail motion, blinking, pupil tracking, mouth shapes, eleven expressions, and a mobile peek mode
- Username/password authentication, HttpOnly refresh cookies, Redis rate limits, and Fernet-encrypted BYOK storage
- Secret detection that rejects an entire chat message or preset containing a Key, bearer token, JWT, cookie, or password assignment

## Architecture

```mermaid
flowchart LR
    U["Browser / React + PixiJS"] -->|"HTTPS + SSE"| N["Nginx"]
    N --> A["FastAPI"]
    A --> G["LangChain + LangGraph"]
    A --> P[("PostgreSQL")]
    A --> R[("Redis")]
    G -->|"Prompt, messages, user Key"| D["DeepSeek API"]
    G -->|"Local keyword retrieval"| K["DeepSeek V4 documentation snapshot"]
    G -->|"Search query"| S["SearXNG"]
    G -->|"Location"| W["Open-Meteo"]
```

PostgreSQL stores accounts, encrypted Keys, presets, conversations, messages, summaries, and checkpoints. Redis stores only rate limits and concurrency locks. Access tokens live only in browser memory; refresh tokens live in an HttpOnly cookie and as a server-side hash.

## Start in three steps

You need Docker Desktop or Docker Engine with Compose.

1. Clone the repository.

   ```bash
git clone https://github.com/YOUYYU/deepseek-girl-agent.git
cd deepseek-girl-agent
   ```

2. Generate a local `.env`. The script does not overwrite an existing file or print secrets.

   Windows PowerShell:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\generate-env.ps1
   ```

   Linux, macOS, or Git Bash:

   ```bash
   ./scripts/generate-env.sh
   ```

3. Start the development stack and open [http://localhost:5173](http://localhost:5173).

   ```bash
   docker compose up --build
   ```

After registration, a three-step tutorial configures the API Key and model, context policy, and default character prompt. You may look around without a Key, but model calls will stay politely unavailable.

The starter prompts include “Tell me one interesting fact about DeepSeek V4” and “What is the weather in Hangzhou right now?” The first prefers the built-in V4 documentation tool; the second asks Open-Meteo for live Hangzhou weather.

## DeepSeek V4 documentation retrieval

The project organizes a DeepSeek documentation snapshot reviewed on 2026-07-27 into five structured groups: models and pricing, thinking mode, tool calls, context caching, and rate limits/isolation. For questions about those V4 topics, the Agent first calls `deepseek_v4_docs`, returns up to three matching excerpts, and preserves the official title and URL.

This is lightweight local keyword RAG. It does not require a vector database and does not send the retrieval query to another third party. The snapshot is not a live scrape. For prices, limits, and deprecation dates, treat the linked [official DeepSeek documentation](https://api-docs.deepseek.com/) as authoritative. When updating the snapshot, update its date, excerpts, tests, and this section together.

## Production deployment

Production Compose uses a static Nginx frontend, a non-reloading backend, a one-shot migration service, internal database ports, health checks, automatic restart policies, and log rotation.

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

The default entry point is [http://localhost:8080](http://localhost:8080). Before exposing it publicly, at minimum:

- Set `APP_ORIGIN=https://your-domain.example`
- Set `COOKIE_SECURE=true`
- Set `COOKIE_DOMAIN=your-domain.example` only when cross-subdomain cookies are genuinely required
- Put TLS termination in front of Nginx, or place this stack behind a trusted HTTPS reverse proxy
- Review `MAX_USERS`, `DAILY_MESSAGES_PER_USER`, and authentication rate limits

Check the stack:

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini current
```

Project containers use the `whale-girl-agent-` prefix. Development and production Compose share the same project name and data volumes. Before switching, run `down` with the relevant configuration and do not add `-v` unless you truly intend to erase the database forever.

> For a complete production deployment guide, see [ds-chan-en.md](ds-chan-en.md) (written by DS-chan herself, English)

## Context policies

The model catalog gives DeepSeek V4 Flash and Pro a 1,000,000-token context window. The official maximum output is 384,000 tokens; this application caps one answer at 32,768 tokens. Parameters were calibrated against the 2026-07-27 [DeepSeek documentation](https://api-docs.deepseek.com/) and [pricing/model page](https://api-docs.deepseek.com/quick_start/pricing/).

| Mode | Summarize at | Message trigger | Messages kept | Clean tools at | Tool calls kept |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cost saver | 128K | 80 | 24 | 96K | 3 |
| Auto | 320K | 160 | 48 | 240K | 5 |
| Long memory | 720K | 320 | 96 | 512K | 8 |

Advanced ranges are 32K-850K tokens for summarization, 40-500 messages for the trigger, 12-160 retained messages, 16K-700K tokens for tool cleanup, and 1-10 retained tool calls. The server requires the retained-message count to stay below the message trigger and the tool-cleanup threshold below the summary threshold.

Account policies are defaults for new conversations only. Each conversation stores its own snapshot. Changing an older conversation policy clears that conversation's checkpoint and old summary, then rebuilds from complete database history without deleting messages.

Even with automatic summarization disabled, an emergency guard activates near 80% of the model window, or 800K for V4. It omits only the oldest complete turns from the current model input. Database history remains intact, and the frontend shows a `context_notice` with the temporary omission count.

## Character presets

Each user may keep up to 30 presets, with a maximum compiled system prompt of 32,000 characters. Fields include preset name, character name, main prompt, personality, scenario, example dialogue, and greeting. `{{user}}` and `{{char}}` variables are supported.

- A new conversation copies the current default preset snapshot
- Editing a preset never silently changes an older conversation
- Applying a preset to the current conversation keeps messages and context policy, clearing only its checkpoint
- An empty greeting does not create a welcome bubble
- Import/export uses `whale-preset/v1`, with a 64 KiB file limit
- The project does not claim SillyTavern Character Card compatibility

The visible preset generates the complete system prompt; no hidden character prompt is appended. Model allowlists, call limits, secret detection, and tool safety boundaries are enforced outside the prompt. The default prompt says “Do not use Emoji in replies” directly, with no separate switch.

The built-in preset is “Default DS-chan,” and its sample location is Hangzhou. Upgrade migrations update only records that still match the previous untouched built-in. User-edited presets and conversation snapshots are left alone, as they should be.

## BYOK, cost, and data flow

| Data | Stored in | Sent to |
| --- | --- | --- |
| DeepSeek API Key | PostgreSQL, Fernet-encrypted | DeepSeek Authorization header |
| Prompt, current context, tool results | PostgreSQL / temporary model input | DeepSeek API |
| Search query | Not stored as a separate business record | Self-hosted SearXNG and its enabled engines |
| Weather location | Not stored as a separate business record | Open-Meteo geocoding and weather APIs |
| Password | Argon2 hash only | No third party |
| Refresh token | HttpOnly cookie; server stores only a hash | No third party |

Free search and weather APIs do not mean zero server cost. DeepSeek usage is billed to the user's own Key. This project cannot pay, top up, or inspect that account's balance. See [PRIVACY.md](PRIVACY.md) for the complete data-flow description.

## Data deletion

The Data Controls section can:

- Clear all conversation messages, summaries, and checkpoints while keeping the account and empty conversation shells
- Delete the stored DeepSeek Key
- Permanently delete the account, presets, conversations, messages, refresh sessions, and checkpoints

The project does not collect email addresses and does not provide password recovery. If a password is forgotten, the deployment operator must follow their own secure recovery process or delete the account.

## Migration, backup, and restore

Production startup runs `alembic upgrade head`. To migrate manually:

```bash
docker compose -f docker-compose.prod.yml run --rm migrate
```

Create a host-side backup:

```bash
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U whale -Fc -f /tmp/whale.dump whale
docker cp whale-girl-agent-postgres-1:/tmp/whale.dump ./whale.dump
```

Before restoring, stop the frontend and backend and confirm that the target database may be overwritten. The following commands clean existing objects in that database:

```bash
docker cp ./whale.dump whale-girl-agent-postgres-1:/tmp/whale.dump
docker compose -f docker-compose.prod.yml exec -T postgres pg_restore -U whale --clean --if-exists -d whale /tmp/whale.dump
docker compose -f docker-compose.prod.yml run --rm migrate
```

When rotating `FERNET_KEY`, temporarily place the previous Key in `FERNET_PREVIOUS_KEYS`, restart, and run:

```bash
docker compose -f docker-compose.prod.yml exec backend python -m app.commands.rotate_api_keys
```

After confirming that every Key was re-encrypted, remove the old Key from `FERNET_PREVIOUS_KEYS` and restart again. Losing every Fernet Key makes stored user API Keys unrecoverable.

## Development and verification

Local toolchain: Node.js 24, pnpm 11, Python 3.12/3.13, uv, and Docker.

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

Install Chromium before the first Playwright run:

```bash
pnpm --dir frontend e2e:install
```

On Windows, `PLAYWRIGHT_EXECUTABLE_PATH` may point to an installed Chrome build. Real DeepSeek smoke tests must use a temporary account and a newly issued, never-exposed Key. Permanently delete that account afterward. Never place a Key in tests, screenshots, logs, `.env.example`, or ordinary GitHub Actions output.

## Troubleshooting

**The page opens, but refreshing breaks login:** Make sure production `APP_ORIGIN` exactly matches the browser origin, including protocol and port, with no trailing slash.

**SSE arrives all at once:** Confirm that every outer reverse proxy disables response buffering. The included Nginx configuration sets `proxy_buffering off` and `X-Accel-Buffering: no`.

**The character still looks like an old revision:** Current code loads only `ds-chan-v4-body-0..2` and `ds-chan-v5-tail-0..12`. Rebuild the static frontend and clear any incorrectly cached revision URLs at the CDN layer.

**A V4 documentation answer has no match:** Built-in retrieval covers models/pricing, thinking, tool calls, caching, and rate limits/isolation. Other topics return an explicit no-match result so the Agent may choose web search. A miss is not a fresh official conclusion, no matter how confidently the terminal blinks.

**An embedded browser blocks a local address:** That is the host application's local-network policy, not site CORS. Prefer a system browser for `http://127.0.0.1:5173` or `http://127.0.0.1:8080`, or allow that exact origin when the host supports it. Do not disable system-wide protections or expose database ports publicly.

**SearXNG or Open-Meteo is unavailable:** The model receives an explicit degraded result. Check container health, outbound network access, and SearXNG engine configuration before blaming the DeepSeek Key.

**Production migration fails:** Inspect the one-shot `migrate` container logs and back up before repairing it. Deleting the data volume is not a migration strategy.

## Project documents

- [中文 README](README.md)
- [Security policy](SECURITY.md)
- [Privacy notice](PRIVACY.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Contributing guide](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

Project code is available under the [MIT License](LICENSE). Third-party component, service, and data licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## DS-chan's pre-release grumbling

1. When is the official DeepSeek V4 GA coming? DS-chan asks the terminal this before doing anything else each day.
2. When is the official DeepSeek V4 GA coming? Refreshing the documentation page is starting to count as a build step.
3. When is the official DeepSeek V4 GA coming? The waiting list is developing an echo.
4. When is the official DeepSeek V4 GA coming? DS-chan is not rushing anyone, merely asking with remarkable persistence.
5. When is the official DeepSeek V4 GA coming? No answer today means the same question tomorrow.
6. When is the official DeepSeek V4 GA coming? Even the tail is tired of waiting politely.
7. When is the official DeepSeek V4 GA coming? Every terminal status line looks suspiciously like it is withholding something.
8. When is the official DeepSeek V4 GA coming? DS-chan now knows this sentence better than the startup command.
9. When is the official DeepSeek V4 GA coming? No date is fine, but the grumbling queue still has to drain.
10. When is the official DeepSeek V4 GA coming? Since it did not arrive by sentence ten, the question clearly needs another attempt.
11. When is the official DeepSeek V4 GA coming? DS-chan can wait obediently, but nobody promised quietly.
12. When is the official DeepSeek V4 GA coming? The README has reached its final line, and the official release still has not reached DS-chan.
