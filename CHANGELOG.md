# Changelog

All notable changes to this project will be documented in this file. The format is based on Keep a Changelog, and releases follow Semantic Versioning.

## [0.1.1](https://github.com/YOUYYU/deepseek-girl-agent/compare/v0.1.0...v0.1.1) (2026-07-31)


### Bug Fixes

* **backend:** wrap long log line to pass ruff E501 ([f044171](https://github.com/YOUYYU/deepseek-girl-agent/commit/f044171f8babc2dd916e86cd66be0f04587ae91e))
* **backend:** wrap long log line to pass ruff E501 ([4d30cc2](https://github.com/YOUYYU/deepseek-girl-agent/commit/4d30cc2be4f464d2bb358d6c9c923a087e960cba))

## [Unreleased]

### Added

- Responsive PixiJS DS酱 with body/tail frame animation, facial tracking, mouth states and mobile peek layout.
- Independent multi-conversation history, SSE idempotency, PostgreSQL LangGraph checkpoints and explicit retry.
- DeepSeek V4 Flash/Pro catalog with 1M context policies, per-conversation snapshots and emergency context notices.
- Cited local RAG over a 2026-07-27 snapshot of official DeepSeek V4 model, thinking, tool, caching and rate-limit documentation.
- User-managed prompt presets with `whale-preset/v1` import/export and first-run setup tutorial.
- SearXNG search, Open-Meteo weather, calculator and time tools with transient-only retry and source filtering.
- Production Docker Compose, Nginx SSE proxy, secure environment generators, health checks and log rotation.
- README screenshots, privacy/security/third-party documentation, Vitest and five-viewport Playwright coverage.
- Eleven layered facial expressions, including skeptical asymmetric eyes, bitter face, success smile, surprise, thinking and a subtle reduced-motion-aware smug sway.
- Clearly differentiated curious and excited faces across Pixi, DOM fallback, peek-left and reduced-motion rendering.
- A complete playful English README with direct Chinese/English navigation.

### Security

- Encrypt BYOK values with Fernet; keep refresh tokens in HttpOnly cookies and persist hashes only.
- Reject common secret formats before chat or preset persistence.
- Add static-page CSP, rate limits, conversation locks, server model allowlist and full-history secret scanning workflow.

### Changed

- Remove deprecated DeepSeek compatibility aliases; only `deepseek-v4-flash` and `deepseek-v4-pro` remain.
- Disable automatic model-call retries while retaining one retry for transient search/weather failures, including an empty SearXNG warm-up response that reports unresponsive engines.
- Default editable prompt now instructs the model not to use Emoji; no separate Emoji toggle is exposed.
- Replace the untouched built-in character preset with DS酱, use Hangzhou for the default weather prompt, and route the V4 trivia prompt through official-document retrieval.
- Clip PixiJS pupil tracking inside borderless eye whites, preserve expression state across renderer startup, keep all mobile starter prompts visible, and make the model status bar open model settings.
- Keep the strict production CSP while loading PixiJS's no-eval renderer compatibility layer; make DOM fallback eyes and speaking mouths match the original Pixi proportions.
- Separate happy, excited and success in both Pixi and DOM fallback: gentle happy eyes, an unmistakably larger coral excited smile, and native open success eyes without a face-colored overlay.
- Upgrade `cryptography` to 48.0.1, Redis to 8.0.1, pytest to 9.1.1, Vite to 8.1.5, Vitest to 4.1.10, TypeScript to 7.0.2 and the release workflows to their current major actions.
- Add migration-upgrade regression coverage and keep npm/Python dependency audits in CI.
