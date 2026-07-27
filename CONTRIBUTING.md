# Contributing

DS酱 Agent is maintained in a private repository. Keep contributions inside the documented scope and never submit API keys, passwords, tokens, private prompts, or user data.

## Development

1. Install Node.js 24, pnpm 11, Python 3.12 or 3.13, uv, Docker, and pre-commit.
2. Run `pnpm install` and `uv sync --project backend`.
3. Run `scripts/generate-env.ps1` on Windows or `scripts/generate-env.sh` on POSIX systems.
4. Run `docker compose up --build` or use `pnpm dev` with PostgreSQL and Redis available.

Before opening a pull request, run:

```bash
pnpm --dir frontend lint
pnpm --dir frontend test
pnpm --dir frontend build
pnpm --dir frontend e2e
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
uv run --project backend pytest backend/tests
docker compose -f docker-compose.prod.yml config --quiet
```

Install Playwright Chromium once with `pnpm --dir frontend e2e:install`. Real DeepSeek tests require a new, unexposed Key and must use a temporary account that is deleted afterward.

Use Conventional Commits. Keep changes focused, add tests for behavior changes, and explain any privacy or security impact in the pull request.

Prompt presets must remain fully user-visible. Do not add hidden persona text, an Emoji switch, arbitrary model/base URL input, or user-configurable safety limits. Default prompt behavior such as “do not use Emoji” belongs in the editable default prompt.

Report vulnerabilities through the private process in `SECURITY.md`, never a public issue.
