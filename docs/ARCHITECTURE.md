# Qwen-PP Architecture v1.7

## Components
- Browser Extension (WXT, React, TypeScript, Shadow DOM): dumb relay.
- Local Daemon (FastAPI + WebSocket, Python 3.12+, SQLite WAL): smart orchestrator.
- Local Dashboard (served by daemon, server-rendered or lightweight React).
- Sandbox (Docker, non-root, read-only root, workspace/artifact mounts only, no secrets by default, network disabled by default).

## Data Flow
1. User -> Extension sidebar -> Start Run.
2. Extension -> Daemon: register tab, get nonce.
3. Daemon -> Extension: inject prompt (or manual relay packet).
4. Extension -> Qwen web DOM: inject / observe.
5. Qwen web -> Extension: observe response (interceptor armed only during run).
6. Extension -> Daemon: raw text / manual relay.
7. Daemon: parse, validate, execute, loop.
8. Daemon -> Dashboard: event stream / state.

## Key Abstractions
- Protocol messages: versioned JSON with Zod validation on both sides.
- State machine: explicit authoritative transitions in daemon.
- Policy: tool metadata = source of truth; config = overrides + hard denies.
- Event sourcing: SQLite WAL; idempotency table; crash recovery.
- Outbound firewall: secret redaction before prompt assembly; audit log without storing secrets.
- Sandbox: default execution environment; local fallback disabled by default, allowlist-first, approval-required.
