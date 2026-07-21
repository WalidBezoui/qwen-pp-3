# Qwen-PP v1.7 Specification

## Product
Name: Qwen-PP (personal, local-first coding agent assistant)
Target user: single personal user on one machine
Deployment: local daemon + browser extension + local dashboard
Cloud services: none
Telemetry: none
Enterprise features: none in v1

## Primary Brain
- Qwen web free tier at https://chat.qwen.ai
- No direct daemon-to-Qwen API calls
- All interaction through browser extension (dumb relay) or manual relay

## Fallback Brain
None in v1

## Default Mode
Human-in-the-loop. Auto-send disabled by default.

## Core Loop
1. User clicks Start Run in sidebar.
2. Daemon creates run_id and session_nonce.
3. Daemon builds prompt (protocol_version, run_id, nonce, task, skill, memory, tools, safety rules).
4. Prompt passes outbound firewall (secret redaction).
5. User previews and confirms send.
6. Extension injects prompt or manual relay shows packet.
7. Qwen web responds.
8. Extension observes completion or user pastes response.
9. Daemon parses response.
10. If valid tool call: validate schema, validate nonce, check policy, request approval if required, execute in sandbox or guarded local fallback, format tool_result, loop.
11. If no tool call: final answer, complete run.
12. Failure / budget / approval denied / rate limit / dangerous uncertainty -> NEEDS_HUMAN.

## Non-Negotiable Rules (14)
1. Qwen web only reasoning brain; daemon does not call Qwen APIs directly.
2. Browser extension is dumb (read DOM, detect states, inject text, click send, sidebar UI, copy/paste relay, session health, heartbeat). Must not parse tool calls, validate schemas, choose tools, execute code, decide policy, store secrets, approve actions, or own run state.
3. Local daemon is smart (run state, prompt building, tool-call parsing, nonce validation, schema validation, policy checks, secret redaction, tool execution, memory retrieval, skill selection, sandbox supervision, crash recovery, dashboard serving).
4. Extension interceptor disarmed by default. Must not observe or parse normal Qwen conversations until Start Run clicked.
5. One active run at a time. One bound browser tab per run. First tab to register wins. Second tab claiming same run_id rejected unless paused and user explicitly rebinds.
6. Manual relay uses exact same daemon parser and validation path as automatic DOM extraction.
7. All outbound content to Qwen web passes through outbound firewall (secret scanning and redaction before prompt assembly is sent).
8. All tool execution passes through policy. Tool metadata is single source of truth for approval defaults. Policy config only contains overrides and hard denies.
9. Every run event-sourced in SQLite. Recoverable after daemon restart.
10. Every tool call idempotent-aware. Side-effecting tools must not be blindly re-executed after crash/restart.
11. All dangerous actions require approval by default (repo.apply_patch, shell.run, git.commit, git.push, package install, local execution fallback).
12. Docker sandbox default execution environment. Local fallback disabled by default, allowlist-first, approval-required, clearly warned.
13. Auto-send disabled by default. Semi-automatic human confirmation default.
14. System fails closed. Unknown tools, invalid schemas, nonce mismatches, missing policy metadata, broken DOM contracts must not result in unsafe execution.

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
