# QPP — Qwen-PP + DeepSeek Multi-Brain (v1.8)

A personal, local-first coding agent assistant that uses **Qwen web** OR **DeepSeek web** free tier as the reasoning brain (configurable, auto-detected). A local daemon provides orchestration, tools, skills, memory, sandboxing, policy enforcement, secret redaction, approvals, and run replay. A browser extension acts only as a dumb relay between the web chat UI and the local daemon.

## Supported Brain Providers (v1.8)
- **Qwen** — https://chat.qwen.ai (default, backward compat)
- **DeepSeek** — https://chat.deepseek.com and https://www.chat.deepseek.com, with DeepThink R1 `<think>` stripping, server-busy detection, wider auto-send jitter

Adding a new provider touches ≤3 files per side (provider definition + DOM adapter). See `docs/BRAIN_PROVIDERS.md`.

## Safety Warning
This software executes code, applies patches, commits to git, pushes to remotes, installs packages, and runs arbitrary commands through approved tool calls. All dangerous actions require approval by default. Review every approval carefully. The sandbox is the default execution environment, but local fallback exists only with explicit allowlist and approval.

## ToS Verification Warning (per-provider)
- **Qwen:** You must verify that using Qwen web through this assistant complies with the current Qwen Terms of Service at https://chat.qwen.ai/tos. This tool does not make direct API calls to Qwen; all brain interaction happens through your browser session. You are responsible for ensuring your usage complies with Qwen's policies.
- **DeepSeek:** You must verify that using DeepSeek web through this assistant complies with the current DeepSeek Terms of Service at https://www.deepseek.com/terms. This tool does not make direct API calls to DeepSeek; all interaction happens through your browser session. You are responsible for ensuring your usage complies with DeepSeek's policies.

## Local-Only Statement
QPP runs entirely on your local machine. There are no cloud services, no telemetry, no analytics, and no external CDN dependencies. The daemon binds only to localhost with a random port. Explicit host_permissions only: `chat.qwen.ai`, `chat.deepseek.com`, `www.chat.deepseek.com`, `127.0.0.1`.

## Quickstart
1. Build the sandbox image: `make sandbox-image`
2. Install dependencies: `make install`
3. Start the daemon: `make dev`
4. Load the browser extension from `apps/extension` in development mode.
5. Open Qwen web at https://chat.qwen.ai **or** DeepSeek web at https://chat.deepseek.com
6. Click Start Run in the extension sidebar — provider auto-detected from URL, badge shows Qwen/DeepSeek.
7. For auto-send (experimental, disabled by default, per-provider opt-in): set `QPP_AUTO_SEND_CONFIRMED_QWEN=true` or `QPP_AUTO_SEND_CONFIRMED_DEEPSEEK=true` or global `QPP_AUTO_SEND_CONFIRMED=true`, understand ToS risks.

## Architecture Summary (v1.8)
- Browser Extension (dumb relay, multi-brain): provider detection via URL, adapter factory (`BaseDomAdapter` + `QwenDomAdapter` + `DeepSeekDomAdapter`), resilient heuristic selectors (no hashed classnames), reads raw DOM text, detects UI states including provider-specific rate-limit banners (`Server busy`), injects text when commanded via daemon-driven `inject_prompt`, clicks send when commanded, shows sidebar UI with provider badge + mismatch guard + doctor check, copies/pastes relay content (same parser path), reports session health, sends heartbeats with provider.
- Local Daemon (smart, provider-aware): owns run state, provider registry (`web_brain/providers/`), provider-aware prompt building (Provider field in preamble, per-provider JSON instruction, `<think>` handling), tool-call parsing with `clean_thinking_tags`, nonce validation, schema, policy, secret redaction, tool execution, memory, skills (now with `{provider}` safe var), sandbox, crash recovery, dashboard. DB `runs` table has `provider` and `bound_provider` columns for event-sourcing completeness (invariant 9). Provider-mismatch guard: one run / one bound tab + provider, explicit rebind consent required.
- Sandbox: Docker-based, non-root, read-only root, workspace-only mounts, network disabled.
- Manual relay is first-class and uses exact same parser path as auto DOM extraction.

## Phase Roadmap
- Phase 0: Scaffold, docs, build tooling (complete upon this commit).
- Phase 0.5: Live spike with mock Qwen page and manual relay loop.
- Phase 1: Core daemon state machine, event sourcing, SQLite WAL, auth, firewall, sandbox.
- Phase 2: Extension dumb relay, sidebar UI, DOM adapter, heartbeat, manual relay.
- Phase 3: Policy engine, approval system, local guarded fallback, secret redaction audit.
- Phase 4: Skills, memory, dashboard, debug bundle, crash recovery.
- Phase 5: E2E tests, mock Qwen page, doctor command, quality gates.
- Phase 8 (v1.8): DeepSeek compatibility — provider registry, resilient selectors, think-tag stripping, provider-mismatch guard, daemon-driven inject_prompt (fixes bypass bug), multi-origin manifest, per-provider ToS + auto-send opt-in, doctor checks, mock-deepseek fixture, BRAIN_PROVIDERS.md.

## Troubleshooting
See docs/TROUBLESHOOTING.md and docs/BRAIN_PROVIDERS.md. For deeper debugging, run `make doctor` or `qppd doctor`, and in browser console run `window.qppDoctor()` to check selectors for current provider.

