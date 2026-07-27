# DS酱 Agent - Handoff Snapshot

Last updated: 2026-07-27

Repository: `H:\Jp\lc`

Remote: `https://github.com/YOUYYU/whale-girl-agent.git` (must remain Private)

## Mission: do not reduce this to an avatar task

The active objective is to finish the whole DS酱 Agent project, harden it, clean its code and Git history, and publish the finished state to the existing private GitHub repository. Recent avatar feedback is only one part of that objective.

Do not claim completion merely because the UI works locally. Completion requires the product work, visual work and release work below, followed by a clean-clone verification and green GitHub Actions.

## The three master plans

### Plan 1 - Agent and product completion

Build the actual multi-conversation BYOK assistant, not a static character demo.

- LangChain/LangGraph streaming agent with DeepSeek V4 Flash and Pro only.
- Persistent conversations, current-thread transcript, resumable conversation switching and a visible new-conversation action.
- User-controlled context policies with account defaults and per-conversation snapshots.
- Tavern-style editable prompt presets with import/export and per-conversation prompt snapshots.
- First-run tutorial for API Key/model, context and editable default prompt.
- Local RAG tool containing the latest reviewed DeepSeek V4 documentation.
- SearXNG search, Open-Meteo weather for Hangzhou, calculator and time tools.
- Secret detection before chat or preset persistence.
- Idempotent SSE, checkpoint rebuilding, summary boundaries and safe context trimming.

Status: the implementation, automated coverage and real product smoke are complete locally. A never-exposed Key entered directly through the local UI passed Flash streaming, documentation RAG, SearXNG and Open-Meteo checks; the temporary account was then permanently deleted through the UI and its user, conversation, messages, state and checkpoint records were verified absent. Do not use any Key previously pasted into a conversation.

### Plan 2 - DS酱 visual and responsive experience

Deliver a cute pixel-anime DS酱 with real frame animation and a usable desktop/tablet/mobile dialogue stage.

- Full character on desktop and tablet; mobile/compact landscape uses `peek-left` with the body on the left and the head leaning right.
- Three toe/heel body frames, thirteen tail frames, blinking, clipped pointer tracking, mouth shapes and reduced-motion behavior.
- Eleven expressions: neutral, happy, excited, sad, curious, skeptical, bitter, smug, surprised, thinking and success.
- Long replies use the right reading area without covering the character; the bubble grows with content and follows the latest text automatically.
- Mobile keeps all three starter prompts, the model selector, character name, bubble and composer on-screen.
- README screenshots must be real current renders and contain no account data, Key, token or private content.

Status: the responsive layout, current sprite animation, eleven expressions and screenshots are implemented. Continue accepting user visual corrections until approved; do not treat the current art as untouchable.

Latest visual checkpoint:

- The DOM fallback no longer draws a black background ring around the eye white.
- The original Canvas pixel eye socket and dark iris contour were retained at the user's request.
- The asset cache revision is `v16-ds-success-eyes`.
- Pupil movement remains integer-rounded and clipped inside the eye white.
- `bitter` is now visibly different from `sad`: compressed eyes, raised inner brows and a wave-shaped bitter mouth.
- `curious` now uses a raised single brow, fixed side gaze with constrained tracking, a small round mouth, a slight head tilt and no sparkle; `excited` keeps both raised brows, sparkle, strong blush and a coral smile.
- `happy`, `excited` and `success` now have independent silhouettes: happy uses softened eyes and a gentle smile; excited uses larger eyes, a wider coral smile, stronger blush and the only sparkle; success keeps the native open-eye construction with a slight upward gaze, raised brows and a restrained smile, with no face-colored eye overlay.
- A real reply containing `棘手` / `麻烦` was verified to select `bitter`; it is not overwritten by `sad`.
- The current eleven-expression Canvas gallery is `docs/screenshots/expression-gallery.png` (102,153 bytes, regenerated 2026-07-28 01:36).

### Plan 3 - Security, release and GitHub delivery

Ship the project safely, including production deployment, documentation, secret/history cleaning and remote verification.

- Development and production Compose, static Nginx, disabled SSE buffering, internal database ports, health checks, restart policies and log rotation.
- README, SECURITY, PRIVACY, THIRD_PARTY_NOTICES, CONTRIBUTING, CHANGELOG and screenshots.
- Ruff, pytest, Biome, Vitest, Playwright, production build, dependency audits, Gitleaks and Docker smoke tests.
- Clean current files, screenshots, logs, build outputs and all Git objects of credentials and obsolete character copy.
- Rewrite all author and committer emails while preserving useful commit history and the existing stash.
- Close superseded Dependabot PRs, delete obsolete Dependabot/release-please branches, force-push with an explicit lease, clean-clone, and repair Actions until green.

Status: production files, docs, CI expansion, most tests and current-tree scanning are complete. The irreversible Git-history rewrite, GitHub cleanup, protected force-push, clean-clone verification and final Actions repair have not been done. This is the main unfinished plan.

## Product state

### Agent and models

- Only `deepseek-v4-flash` and `deepseek-v4-pro` are enabled.
- Both catalog entries use a 1,000,000-token context window and 384,000-token official output maximum. The application caps one answer at 32,768 tokens.
- Model calls have no automatic retry. Search and weather retry one transient network failure; search also retries once when a SearXNG warm-up response is empty and reports unresponsive engines.
- `deepseek_v4_docs` performs local keyword RAG over a 2026-07-27 official-documentation snapshot. It covers models/pricing, thinking mode, tool calls, context caching and rate-limit isolation, returns official sources and explicitly downgrades no-match results.
- Tool output is treated as untrusted data. Public URLs are filtered and cited.
- API Keys, bearer tokens, JWTs, cookies and password assignments are rejected before chat or preset persistence.

### Context policies

- Cost saver: 128K tokens / 80 messages, keep 24, clean tools at 96K, keep 3 calls.
- Auto: 320K tokens / 160 messages, keep 48, clean tools at 240K, keep 5 calls.
- Long memory: 720K tokens / 320 messages, keep 96, clean tools at 512K, keep 8 calls.
- Advanced settings are server-validated against the V4 model window.
- Account defaults affect only new conversations; each conversation stores an independent snapshot.
- Changing a conversation policy clears its checkpoint and summary, then rebuilds from database history without deleting messages.
- Disabling summarization still leaves the 800K emergency guard. It trims only the current model input and emits `context_notice`; database history remains intact.
- Database context is loaded newest-first in pages until the token budget is reached, rather than using a fixed 100-message query.

### Prompt presets

- Built-in preset: `默认 DS酱`; its complete system prompt is visible and editable.
- There is no Emoji switch. The default prompt directly says not to use Emoji.
- Create, edit, copy, rename, delete, set default, import, export and apply-to-current-conversation are supported.
- Format: `whale-preset/v1`; maximum file size 64 KiB, maximum 30 presets per user and 32,000 compiled characters.
- `{{user}}` and `{{char}}` are supported.
- Applying a preset keeps messages and the context policy, clears the checkpoint and stores a new conversation snapshot.
- Migration `20260727_0007` updates only untouched prior built-ins using SHA-256 fingerprints. User-edited presets and snapshots remain unchanged.

### Frontend and data flow

- React, Vite, PixiJS, Zustand, React Markdown, Lucide and SSE.
- The left side contains the permanent conversation list and current-thread transcript.
- Settings tabs: model, context, prompt presets, interface and data control.
- Access tokens stay in memory; refresh tokens use HttpOnly cookies.
- API Key fields exist only in component memory and clear only after a successful save.
- PostgreSQL stores accounts, encrypted Keys, presets, conversation snapshots, messages, summaries and checkpoints.
- Redis stores rate limits and short-lived conversation locks.

## Worktree safety and Git state

- Active branch: `codex/release-hardening`.
- Local baseline commit: `d3e1220` (`docs: sync wave 3 progress`).
- Last confirmed remote `main` baseline: `d3e1220`. Fetch and verify again immediately before any push.
- The worktree contains a large set of intentional modified and untracked release files. Never reset, clean, checkout over or discard them.
- Preserve `stash@{0}: On main: wip: frontend auth and settings`.
- The stash parent is `99c973d`; it contains five frontend files. Do not apply, overwrite, pop or drop it before exporting and reconstructing it during the history rewrite.
- Required author/committer email: `173568221+YOUYYU@users.noreply.github.com`.
- Do not create a public release and do not change the repository address or visibility.
- Never run `docker compose down -v`; development and production use persistent named data volumes.

## Verification evidence already obtained

- Backend Ruff passed.
- Backend pytest: 38 passed, including the final SearXNG warm-up regression, context policy, snapshots, Secret rejection, tool retry, preset isolation and migration `0007` coverage.
- A clean temporary PostgreSQL database upgraded through Alembic `20260727_0007`.
- The production database is at `20260727_0007`.
- Frontend Biome passed (47 checked files after the latest eye/expression changes).
- Frontend Vitest: 38 passed.
- Playwright core scenarios passed across `390x844`, `430x932`, `844x390`, `768x1024` and `1280x720`; the latest full run reported 13 passed with four opt-in screenshot tasks skipped.
- Targeted Playwright coverage passes for real-reply `bitter` selection, Canvas-unavailable DOM fallback and curious/excited differentiation in both Pixi and fallback rendering.
- The opt-in eleven-expression screenshot run passed and regenerated `expression-gallery.png`.
- Frontend type checking passed with incremental cache disabled in the restricted Windows sandbox.
- The latest frontend production bundle passed when written to a clean system-temporary output directory.
- Frontend dependency audit reported no known vulnerabilities.
- `cryptography` is locked at 48.0.1, Redis at 8.0.1 and pytest at 9.1.1; the upgraded isolated-container backend run reported 38 passing tests.
- Frontend and exported production Python dependency audits reported no known vulnerabilities. The earlier production image audit also passed; the post-upgrade in-image repeat was blocked by local egress review and remains covered by CI.
- Current-tree Gitleaks passed after the v14 visual/CSP fix.
- Production Compose was rebuilt from the final v16 source and is healthy at `http://localhost:8088`; migration `20260727_0007` is current, the static bundle contains `v16-ds-success-eyes`, Pixi stays active under the strict CSP, and API responses retain `X-Accel-Buffering: no`.
- The latest verification after the happy/excited/success correction passed Ruff check/format, 38 backend tests on a fresh `0007` database, Biome, 38 Vitest tests, non-incremental TypeScript checks, a production Vite build, 13 Playwright scenarios, the opt-in expression gallery, the frontend production dependency audit, current-tree Gitleaks and full-history Gitleaks across 19 commits.
- A temporary local account passed real DeepSeek V4 Flash streaming, cited V4 documentation RAG, warmed SearXNG search and Hangzhou Open-Meteo weather. It was permanently deleted through the UI; its known conversation and all three checkpoint tables were verified empty afterward.
- A current-source Vite preview was left running at `http://127.0.0.1:4173` and returned HTTP 200 at the end of the latest session.

## Known blockers and residual risks

### Exposed Key

A DeepSeek Key was pasted into prior conversation messages. Treat it as compromised, ensure it is revoked, and never use it for testing. A separate never-exposed Key was entered directly through the local settings UI for the successful real smoke and was removed when the temporary account was permanently deleted. No Key is stored in the repository, screenshots or test artifacts.

### Historical Gitleaks finding

Full-history Gitleaks still finds one old low-value CI Fernet test string:

- Commit: `13a6c64b642018f6d21d4cfa331f779ad16fa59c`
- Path: `.github/workflows/ci.yml`
- It is not the user's DeepSeek Key, but it must still be rewritten out of history.
- The current CI file already uses a low-entropy test placeholder.

Do not paste the historical matched value into the handoff, a commit message or logs. Generate a local `git filter-repo --replace-text` mapping from the scanner result and keep that mapping in the system temporary directory.

### Windows sandbox cache permissions

Some generated directories were created under a different execution identity and cannot be emptied by the current restricted runner:

- `frontend/node_modules/.vite-temp`
- `frontend/node_modules/.tmp`
- `frontend/test-results`
- `frontend/dist`

This is not a test failure. Useful restricted-runner workarounds:

- Vitest: invoke `vitest.CMD run --configLoader runner`.
- TypeScript: run each project with `--incremental false`.
- Vite: use `build --configLoader runner --outDir <system-temp-directory> --emptyOutDir`.
- Playwright: set `PLAYWRIGHT_EXECUTABLE_PATH` to the installed Chrome and use `--output <system-temp-directory>`.

Docker builds use clean image filesystems and must still be run normally for the final release gate.

## Required release sequence

Follow this order. Do not jump directly to push.

1. Read this file completely, run `git status`, inspect the latest diff and preserve all user changes.
2. Re-run the full frontend E2E suite after the latest eye/bitter change, not only the targeted tests.
3. Rebuild development and production Compose with the latest frontend, apply/check migration `0007`, inspect desktop and mobile, and verify `/health`, SSE buffering and all container health checks.
4. Stop and remove only the disposable test containers if they still exist: `whale-girl-agent-test-postgres` and `whale-girl-agent-test-redis`. Do not remove named application data volumes.
5. Run Ruff, all 37+ backend tests, Biome, all 38+ Vitest tests, full Playwright, production build, frontend audit, Python image audit and current-tree Gitleaks.
6. Use a new non-exposed Key, entered only in the local UI, to smoke-test Flash, DeepSeek V4 documentation RAG, SearXNG and Open-Meteo. Permanently delete the temporary account afterward. If no new Key is available, report this single gate accurately and continue all non-Key work.
7. Review tracked files, untracked files, screenshots, logs, build outputs and user-visible copy for credentials, old character names and obsolete claims.
8. Set the repository Git identity to `173568221+YOUYYU@users.noreply.github.com`, stage all intended release changes and create the release-hardening commit(s).
9. Before history rewriting, export `stash@{0}` as a binary-safe patch plus metadata into the system temporary directory and record its parent/base and file list. Verify the export can reconstruct the same five-file stash.
10. Install `git-filter-repo` if still absent. Rewrite the historical CI test value and every author/committer email while preserving commit structure. Reconstruct an equivalent stash on the rewritten history.
11. Remove filter-repo backup refs, old backup refs and expired reflogs. Re-run Gitleaks across all branches, tags, remote refs and the reconstructed stash until there are no findings.
12. Inspect the private GitHub repository. Close the seven superseded Dependabot PRs and delete obsolete Dependabot/release-please branches only after confirming they are replaced by the current work.
13. Fetch immediately before pushing and verify remote `main` is still the expected baseline. Use an explicit force-with-lease against that exact object; never use an unqualified force push.
14. Clone the private repository into a clean temporary directory and run migration, tests, audits, dev/prod Compose smoke and screenshot checks from the clone.
15. Watch GitHub Actions and fix failures until every required check is green. Keep the repository Private and do not create a public GitHub Release.

## Definition of done

All three master plans are complete only when every item below is true:

- Context controls, presets, onboarding, RAG, multi-conversation chat, tools and Secret rejection work in the shipped build.
- DS酱 is visible and usable on desktop, tablet, portrait mobile and compact landscape; the final user-approved eyes, mouth, tail and expression rendering are in the shipped bundle.
- The three required README captures plus the expression gallery are current, real and free of sensitive data.
- Development and production Compose pass full-chain smoke tests.
- A newly issued Key passes the real Flash smoke test and the temporary account is permanently deleted, or the missing new Key is explicitly recorded as the only external gate.
- Current files and complete Git history pass Gitleaks; all author and committer emails use the required noreply address.
- The original stash has an equivalent reconstructed stash after rewriting.
- The existing private `main` is updated with lease protection, a clean clone passes, and GitHub Actions is fully green.

Until then, say exactly what remains. Do not report the project as released or fully complete.
