# Contributing

Whale Girl Agent is a public technical demo. Keep contributions inside the documented scope and never submit API keys, passwords, tokens, private prompts, or user data.

## Development

1. Install Node.js 24, pnpm 11, Python 3.12 or 3.13, uv, Docker, and pre-commit.
2. Run `pnpm install` and `uv sync --project backend`.
3. Copy `.env.example` to `.env`, then replace every secret placeholder.
4. Run `docker compose up --build` or use `pnpm dev` with PostgreSQL and Redis available.

Before opening a pull request, run `pnpm lint`, `pnpm test`, `pnpm build`, `uv run --project backend ruff check backend`, and `uv run --project backend pytest backend/tests`.

Use Conventional Commits. Keep changes focused, add tests for behavior changes, and explain any privacy or security impact in the pull request.
