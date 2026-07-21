# QPP Architecture v1.8 — Multi-Brain (Qwen + DeepSeek)

## Components
- Browser Extension (WXT, React, TypeScript, Shadow DOM, multi-brain): dumb relay, provider detection, adapter factory (BaseDomAdapter + QwenDomAdapter + DeepSeekDomAdapter), resilient heuristic selectors (no hashed classnames), provider badge + mismatch guard + doctor check.
- Local Daemon (FastAPI + WebSocket, Python 3.12+, SQLite WAL, provider registry): smart orchestrator, provider-aware prompt builder, parser with think-tag stripping, session health with provider phrases, auto-send per-provider.
- Local Dashboard (served by daemon, lightweight React): shows provider per run.
- Sandbox (Docker, non-root, read-only root, workspace/artifact mounts only, no secrets by default, network disabled by default).

## Data Flow (v1.8)
1. User -> Extension sidebar -> Start Run (provider auto-detected from URL or override, badge shows Qwen/DeepSeek).
2. Extension -> Daemon: register tab with provider + origin, get nonce + provider + inject_prompt (daemon-driven, fixes bypass).
3. Daemon -> Extension: inject_prompt packet (provider-aware prompt with Provider field, json instruction, think handling).
4. Extension -> Web brain DOM (Qwen or DeepSeek): inject via adapter, observe.
5. Web brain -> Extension: observe response (interceptor armed only during run), strip provider wrapper (<think>) for tool extraction.
6. Extension -> Daemon: raw text / manual relay with provider + origin, same parser path.
7. Daemon: clean_thinking_tags, parse, validate schema + nonce, policy check, approval if needed, execute in sandbox, format tool_result, loop with next inject_prompt.
8. Daemon -> Dashboard: event stream / state with provider column.
9. Provider mismatch guard: second tab from different provider claiming same run_id rejected with PROVIDER_MISMATCH, requires explicit rebind consent.

## Key Abstractions
- Providers: registry pattern both sides — `web_brain/providers/` (daemon) + `lib/providers/` + `lib/dom-adapter/` (extension). New brain = new file, not branching.
- Protocol messages: versioned JSON (v1.8, additive provider field optional, backward compat with 1.7), Zod validation both sides.
- State machine: explicit authoritative transitions, unchanged, but health includes PROVIDER_MISMATCH.
- Policy: tool metadata = source of truth; config = overrides + hard denies; provider-agnostic.
- Event sourcing: SQLite WAL, runs table now provider + bound_provider columns, event_store optional provider column, idempotency, crash recovery, migration b2c3d4e5f6a7.
- Outbound firewall: secret redaction before prompt assembly; audit log without secrets; provider-aware ToS warnings.
- Sandbox: default execution environment; local fallback disabled by default, allowlist-first, approval-required.
- Fail-closed: unknown tools, invalid schemas, nonce mismatches, missing policy metadata, broken DOM contracts, provider mismatch, unknown provider do not result in unsafe execution. Fallback to NEEDS_HUMAN + manual relay.

