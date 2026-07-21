# Security Model v1.8 — Multi-Brain

## Threat Model
- Single personal user on one machine.
- No multi-tenant isolation needed beyond sandbox per tool execution.
- Main risks: prompt injection, secret leakage, destructive tool execution, DOM contract breakage causing unsafe parsing, provider-specific rate-limit / ToS exposure, provider-mismatch leading to cross-brain confusion.

## Defenses
- Extension is dumb (no parsing, no policy, no execution) — provider detection via URL is allowed, but still dumb per spec.
- Daemon owns all smart logic, now provider-aware via registry `web_brain/providers/`.
- Nonce validation per turn prevents replay / injection (provider param does not weaken nonce).
- Schema validation on all IPC messages, including provider field optional for backward compat.
- Policy checks before execution, provider-agnostic.
- Secret redaction in outbound prompts, logs, memory, artifacts, debug bundles, including per-provider quirks.
- Sandbox: non-root, read-only root, no secret mounts, network disabled by default, resource limits.
- Local fallback: disabled by default; allowlist-first; approval-required; clearly warned.
- Auth: localhost-only, random port, token auth, WebSocket handshake timeout, dashboard OTP-to-cookie (HttpOnly SameSite=Strict), host/origin/referer validation, no token in long-lived URL. Host_permissions explicit list only: `chat.qwen.ai`, `chat.deepseek.com`, `www.chat.deepseek.com`, `127.0.0.1` — no `<all_urls>`.
- Fail-closed: unknown tools, invalid schemas, nonce mismatches, missing policy metadata, broken DOM contracts, unknown provider, provider-mismatch do not result in unsafe execution. Unknown DOM state fails to `NEEDS_HUMAN` + manual relay fallback.
- Provider-mismatch guard: one active run / one bound tab / one provider invariant. Second tab from different provider claiming same run_id rejected with `PROVIDER_MISMATCH` (expected vs attempted), requires explicit rebind consent (`rebind_run` with `consent:true`) — surfaced in sidebar/overlay.
- Sandbox supervisor (`sandbox/supervisor.py`) uses Docker/Podman with strict isolation (`--rm`, `--network none`, `--read-only`, `--user sandbox`, memory/CPU/pids limits, `no-new-privileges`, `cap-drop ALL`).
- Workspace and artifacts mounted only; secrets, Docker socket, host home not mounted (`sandbox/supervisor.py`).
- Local fallback (`sandbox/local_fallback.py`) disabled by default; allowlist-first (`ALLOWLIST`); no `shell=True`; argv-only execution; cwd restricted to workspace; environment sanitized; approval required for execution.
- Memory manager (`memory/secret_scan.py`) blocks secret storage (`contains_secrets`) and prevents secret retrieval injection (`memory/search.py` with FTS5 and budget limits).
- Outbound firewall (`firewall/`) scans all outbound sources (user task, file contents, diffs, terminal output, test logs, memory, skill prompts, tool results) with strict pipeline order: collect → size limits → secret scan → redaction → sensitivity review → attachment decision → char budget → user preview → send/relay.
- Extended secret patterns (`firewall/secret_patterns.py`): AWS keys, GitHub/GitLab/Slack tokens, Google API keys, private keys, JWTs, DB connection strings, password assignments, `.env` values, high-entropy strings.
- Redaction replaces secrets with `[REDACTED:{label}]`; does not silently remove; logs events without storing secret values (`firewall/redaction_hook.py`).
- Required secret flow: default is keep redacted; user must explicitly choose `include_once_explicit_consent` with `consent_granted=True` to include once (`redaction_hook.py`).
- Attachment thresholds (`firewall/attachment.py`): `inline_char_threshold` (default 2000), `attachment_char_threshold` (default 10000); exceeds inline → artifact + excerpt; exceeds attachment → no full inline content.
- Policy engine (`policy/engine.py`): tool metadata is source of truth; config supports overrides and deny list; hard deny overrides metadata; unknown tool metadata fails closed; unknown side_effect requires approval.
- Approval requests (`policy/approval_requests.py`): full object (`approval_id`, `run_id`, `tool_call_id`, `tool`, `args_preview`, `risk_level`, `diff_preview`, `command_preview`, `reason`, `created_at`, `timeout`).
- Approval timeout (`timeout` parameter, default 1800s) moves run to `NEEDS_HUMAN` (`approval_requests.py`).
- Approval decisions: `allow`, `reject`, `edit`; edit changes args and triggers re-validation (schema + policy) via `validate_edited_args()`.
- Policy decision events (`policy/decision_events.py`) provide audit logging (`PolicyDecisionLog`).
- Auto-send (`daemon/qpp_daemon/auto_send.py` v1.8): disabled by default (`auto_send: False`); requires explicit per-provider confirmation (`QPP_AUTO_SEND_CONFIRMED_QWEN=true` or `QPP_AUTO_SEND_CONFIRMED_DEEPSEEK=true` or global `QPP_AUTO_SEND_CONFIRMED=true`); never bypasses approvals, firewall, or policy denies; rate pacing (`min_delay`/`max_delay`) per-provider from registry (DeepSeek wider: 8-90s daemon, 5-12s extension) uses randomized jitter for load smoothing (not evasion); automatic stop conditions (challenge detected, login wall, suspected rate limit including DeepSeek-specific `server busy`/`high traffic`/`busy now`, DOM broken, approval needed, loop guard, budget exceeded, provider_mismatch, deepseek_server_busy); audit events logged without secrets, include provider; visible automation indicator (`visible_indicator`); easy pause/cancel (`pause()` / `cancel()`); does not resume after cancel without reset.
- ToS verification per provider:
  - Qwen: https://chat.qwen.ai/tos
  - DeepSeek: https://www.deepseek.com/terms
  - User must verify compliance for each provider used. Manual mode remains default.
- Parser hardening (`web_brain/parser.py` v1.8): `clean_thinking_tags` strips `<think>...</think>`, `<thought>...</thought>`, `◁think▷` before JSON extraction — handles DeepSeek R1 chain-of-thought wrappers, generic across providers. Pipeline: unicode ws → ab comparison → think stripping → line numbers → balanced JSON extraction → {strict,fenced,repair}. Reduces prompt injection risk from thinking blocks.
- Prompt builder (`web_brain/prompt_builder.py` v1.8): provider field additive in preamble, per-provider quirks (header note, json instruction, thinking handling, ack instruction, safety footer). Prevents model from hiding tool calls inside thinking.
- Session health (`web_brain/session_health.py` v1.8): provider-aware health phrases — rate-limit detection includes DeepSeek phrases `server busy`, `high traffic`, etc.
- DB migration (`b2c3d4e5f6a7_add_provider_v18.py`): adds `provider` and `bound_provider` to `runs` table, plus optional `provider` to `event_store` for audit completeness (invariant 9 event sourcing).
- Extension DOM adapters (`lib/dom-adapter/base.ts` + `qwen.ts` + `deepseek.ts`): resilient heuristics, avoid hashed classnames (`.f9bf7997` rotate on deploy), fail-closed to `NEEDS_HUMAN` + manual relay, `doctor` selector health check via `window.qppDoctor()` and mock fixtures.
- Manual relay uses exact same parser path including think-tag stripping — satisfies invariant 6 under multi-brain.
- No telemetry, no external CDN, no analytics, no headless browser in production v1.

