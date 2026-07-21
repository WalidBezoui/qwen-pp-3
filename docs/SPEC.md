# QPP v1.8 Specification — Multi-Brain (Qwen + DeepSeek)

## Product
Name: QPP (Qwen-PP + DeepSeek, personal, local-first coding agent assistant, v1.8)
Target user: single personal user on one machine
Deployment: local daemon + browser extension + local dashboard
Cloud services: none
Telemetry: none
Enterprise features: none in v1

## Primary Brains (v1.8)
- Qwen web free tier at https://chat.qwen.ai (default, backward compat)
- DeepSeek web free tier at https://chat.deepseek.com and https://www.chat.deepseek.com
- No direct daemon-to-brain API calls (no Qwen API, no DeepSeek API)
- All interaction through browser extension (dumb relay) or manual relay
- Provider registry: `web_brain/providers/` daemon + `lib/providers/` + `lib/dom-adapter/` extension — adding third brain ≤3 files per side
- Provider auto-detection via URL origin, explicit override when auto_detect false, provider field in protocol v1.8 (additive, optional)

## Fallback Brain
None in v1 / v1.8 (multi-brain is not fallback, it's registry)

## Default Mode
Human-in-the-loop. Auto-send disabled by default. Per-provider explicit opt-in required for auto-send (QPP_AUTO_SEND_CONFIRMED_QWEN or QPP_AUTO_SEND_CONFIRMED_DEEPSEEK or global).

## Core Loop (v1.8 provider-aware)
1. User opens Qwen or DeepSeek web, clicks Start Run in sidebar (provider badge shows detected).
2. Daemon creates run_id, session_nonce, provider (from origin or override), stores in runs table provider column.
3. Daemon builds prompt (protocol_version 1.8, run_id, nonce, provider, task, skill, memory, tools, provider quirks — json instruction, think handling, ack instruction, safety rules).
4. Prompt passes outbound firewall (secret redaction).
5. User previews and confirms send (daemon-driven inject_prompt packet, fixes pre-existing bypass bug).
6. Extension injects prompt via adapter (QwenDomAdapter or DeepSeekDomAdapter, resilient heuristics, no hashed classnames) or manual relay shows packet.
7. Web brain (Qwen or DeepSeek) responds — DeepSeek R1 may emit <think>...</think> before final answer.
8. Extension observes completion (isStreaming via stop button heuristic) or user pastes response.
9. Daemon parser cleans thinking tags (clean_thinking_tags), then parses response via balanced JSON extraction (strict/fenced/repair).
10. If valid tool call: validate schema, nonce, check policy, request approval if required, execute in sandbox or guarded local fallback, format tool_result, loop with next inject_prompt (daemon-driven).
11. If no tool call: final answer (stripped of thinking tags for display), complete run.
12. Failure / budget / approval denied / rate limit (including DeepSeek server busy/high traffic) / provider mismatch / dangerous uncertainty -> NEEDS_HUMAN + manual relay fallback + provider badge.

## Non-Negotiable Rules (16, extended for multi-brain)
1. Web brain only reasoning brain (Qwen or DeepSeek); daemon does not call Qwen or DeepSeek APIs directly.
2. Browser extension is dumb (read DOM, detect states, detect provider via URL, inject text, click send, sidebar UI, copy/paste relay, session health, heartbeat, doctor check). Must not parse tool calls, validate schemas, choose tools, execute code, decide policy, store secrets, approve actions, or own run state.
3. Local daemon is smart (run state, provider registry, prompt building provider-aware, tool-call parsing with think stripping, nonce validation, schema validation, policy checks, secret redaction, tool execution, memory retrieval, skill selection, sandbox supervision, crash recovery, dashboard serving).
4. Extension interceptor disarmed by default. Must not observe or parse normal web conversations until Start Run clicked.
5. One active run at a time. One bound browser tab + one provider per run. First tab to register wins with provider. Second tab from different provider claiming same run_id rejected with PROVIDER_MISMATCH unless paused and user explicitly rebinds with consent (rebind_run + consent:true).
6. Manual relay uses exact same daemon parser and validation path (including think stripping) as automatic DOM extraction.
7. All outbound content to web brain passes through outbound firewall (secret scanning and redaction before prompt assembly is sent).
8. All tool execution passes through policy. Tool metadata is single source of truth for approval defaults. Policy config only contains overrides and hard denies.
9. Every run event-sourced in SQLite with provider field (runs.provider, runs.bound_provider, event_store.provider optional). Recoverable after daemon restart. Migration b2c3d4e5f6a7.
10. Every tool call idempotent-aware. Side-effecting tools must not be blindly re-executed after crash/restart.
11. All dangerous actions require approval by default (repo.apply_patch, shell.run, git.commit, git.push, package install, local execution fallback).
12. Docker sandbox default execution environment. Local fallback disabled by default, allowlist-first, approval-required, clearly warned.
13. Auto-send disabled by default, per-provider opt-in required. Semi-automatic human confirmation default. Wider jitter for DeepSeek due to stricter limits. Never bypasses approvals/firewall/policy.
14. System fails closed. Unknown tools, invalid schemas, nonce mismatches, missing policy metadata, broken DOM contracts, provider mismatch, unknown provider must not result in unsafe execution. Fail to NEEDS_HUMAN + manual relay.
15. Explicit host_permissions only: chat.qwen.ai, chat.deepseek.com, www.chat.deepseek.com, 127.0.0.1 — no <all_urls>.
16. No hashed classnames anchoring (e.g., .f9bf7997) — use resilient heuristic/positional selectors, doctor check validates live selectors, fail-closed.


## State Machine States
DISARMED, CREATED, PROMPT_BUILDING, COMPACTING, OUTBOUND_FIREWALL, AWAITING_USER_SEND, RELAY_WAITING, AWAITING_BRAIN, STREAMING, RESPONSE_COMPLETE, RESPONSE_UNCERTAIN, PARSING, TOOL_PROPOSED, FINAL_ANSWER, POLICY_CHECK, AWAITING_APPROVAL, EXECUTING_TOOL, TOOL_RESULT_READY, RESUMING, NEEDS_HUMAN, COMPLETED, CANCELED, FAILED.

Rules:
- DISARMED default.
- Start Run: DISARMED -> CREATED.
- Terminal states return to DISARMED.
- RELAY_WAITING reachable from any state where bound-tab-dependent action is pending.
- Heartbeat loss during AWAITING_USER_SEND, AWAITING_BRAIN, STREAMING, RESPONSE_UNCERTAIN, OUTBOUND_FIREWALL, or COMPACTING -> RELAY_WAITING when manual continuation possible.
- Heartbeat loss during EXECUTING_TOOL or AWAITING_APPROVAL -> NEEDS_HUMAN.
- COMPACTING only at safe prompt-boundary states: PROMPT_BUILDING, TOOL_RESULT_READY, RESUMING.
- COMPACTING must not interrupt STREAMING, EXECUTING_TOOL, AWAITING_APPROVAL.
- AWAITING_APPROVAL idle timeout default 1800s; timeout -> NEEDS_HUMAN.
- Task-turn validation failures count toward validation_max_strikes (default 2).
- Housekeeping turns (e.g. compaction summary requests) must not consume strikes.
- First task-turn validation failure sends one reformat request.
- Second task-turn validation failure -> NEEDS_HUMAN.

## Security
- Localhost-only daemon binding, random port.
- Token auth, WebSocket auth handshake with timeout.
- Dashboard OTP-to-cookie auth; HttpOnly SameSite=Strict session cookie.
- Host header validation; Origin/Referer validation for state-changing requests.
- No token in long-lived URL; no secrets in logs.
- No secrets in memory/prompts unless explicitly approved.
- Outbound secret scanning; redaction placeholders like [REDACTED:aws_key]; redaction audit log without storing secret.
- Sandbox: network disabled by default, resource limits, non-root execution, read-only root filesystem where possible, workspace-only mounts, artifact-only mounts, no secret mounting by default.
- Command allowlist-first local fallback; no arbitrary shell by default; approval for execution tools; deny list for destructive operations; fail-closed unknown policy.
- Nonce validation; prompt-injection-resistant tool-call parsing.
- External MCP disabled by default; no direct daemon HTTP calls to Qwen web; no cookie extraction; no headless browser automation in production v1; no telemetry; no external CDN; no analytics.

## Error Taxonomy (typed, stable codes)
ConfigError, AuthError, SchemaError, NonceError, PolicyDenied, ApprovalTimeout, ApprovalDenied, ToolTimeout, ToolConflict, ToolDisabled, SandboxError, DomContractError, CompletionUncertain, ParseError, LoopGuardTripped, BudgetExceeded, SessionError, RateLimitSuspected, TabLost, RelayTimeout, ValidationStrike, HousekeepingFallback, InternalError.
Each error must include: code, user-facing message, technical detail for logs, recovery hint, run/turn/tool context.
Never expose secrets or full stack traces in normal UI.

## Tech Stack
Daemon: Python 3.12+, asyncio, Pydantic v2, FastAPI/localhost HTTP/WebSocket, SQLite WAL, SQLAlchemy 2.0, Alembic, structlog, Docker SDK / Podman API, pytest, pytest-asyncio, ruff, mypy.
Extension: WXT, React, TypeScript strict, TailwindCSS or plain CSS in Shadow DOM, Zod, Vitest, Playwright E2E, ESLint, Prettier.
Shared: JSON Schema / Zod / Pydantic protocol definitions; versioned protocol messages.
Dashboard: served locally by daemon; simple server-rendered HTML or lightweight React bundle; no external CDN; no analytics; token-cookie auth.

## Quality Gate (per task)
1. Code implemented.
2. Unit/integration tests exist.
3. Tests pass.
4. Lint passes.
5. Typecheck passes.
6. Docs updated.
7. Acceptance criteria mapped.
8. Manual test steps listed.
9. Known limitations documented.
10. No critical TODO in touched path.
