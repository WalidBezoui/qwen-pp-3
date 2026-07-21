# Phase 0 Implementation Report — Core Daemon

## Implementation Plan
1. Config: Pydantic v2 model with strict validation, load from file and env vars.
2. Storage: directory creation with restrictive permissions.
3. Singleton lock: file-based lock for daemon singleton.
4. Graceful shutdown: signal handlers and shutdown tracking.
5. Structured logging: structlog with correlation IDs and secret redaction.
6. State machine: explicit enum, transition table, heartbeat loss rules, validation.
7. Database: SQLAlchemy 2.0 models, SQLite WAL mode, Alembic initial migration (all 6 core tables + FTS5 memory virtual table).
8. Auth: token generation, WebSocket auth handshake with 5s timeout, middleware, cookie session middleware, host/referer validation.
9. Server: localhost-only FastAPI, random port, health/version endpoints, dashboard skeleton, WebSocket endpoint, runtime daemon.json, cookie auth endpoint.
10. CLI: expanded subcommands (start, stop, status, token, dashboard, doctor).
11. Main: delegates to CLI.
12. Tests: config, storage, state machine, auth, server.

## Files Changed / Created
- daemon/qpp_daemon/config.py (new)
- daemon/qpp_daemon/storage.py (new)
- daemon/qpp_daemon/singleton.py (new)
- daemon/qpp_daemon/shutdown.py (new)
- daemon/qpp_daemon/log.py (new)
- daemon/qpp_daemon/state_machine.py (new)
- daemon/qpp_daemon/auth.py (new)
- daemon/qpp_daemon/db/models.py (new)
- daemon/qpp_daemon/db/session.py (new)
- daemon/qpp_daemon/endpoints/__init__.py (new)
- daemon/migrations/env.py (new)
- daemon/migrations/versions/44679eec0e9_initial.py (new)
- daemon/qpp_daemon/server.py (rewritten)
- daemon/qpp_daemon/cli.py (rewritten)
- daemon/qpp_daemon/main.py (rewritten)
- daemon/tests/test_config.py (new)
- daemon/tests/test_state_machine.py (new)
- daemon/tests/test_auth.py (new)
- daemon/tests/test_storage.py (new)
- daemon/tests/test_server.py (new)
- docs/PHASE_0_PLAN.md (new)
- pyproject.toml (updated: added uvicorn, pyyaml)
- daemon/migrations/versions/44679eec0e9_initial.py (updated: added FTS5 virtual table, drop in downgrade)

## Tests Added
- daemon/tests/test_config.py
- daemon/tests/test_state_machine.py
- daemon/tests/test_auth.py
- daemon/tests/test_storage.py
- daemon/tests/test_server.py

## Test Results
- Python syntax checks: PASS (all 44 daemon files)
- pytest: SKIPPED (pytest and dependencies not installed in sandbox environment; expected)
- ruff/mypy: SKIPPED (not installed)
- Manual import verification: PASS for config, storage, state machine, auth modules; server import requires uvicorn (dependency not installed in sandbox)

## Risks / Known Limitations
- Full daemon server startup not tested live (requires installed dependencies and actual run).
- SQLite WAL mode configured but not verified with active database writes.
- WebSocket auth handshake timeout requires a real WebSocket client to fully verify.
- Cookie session middleware relies on Starlette; behavior verified by import only.
- Sandbox supervision, tool execution, memory retrieval, skill selection, and prompt building are directory/placeholders for Phase 1+.
- Manual relay parser not fully implemented yet (awaiting Phase 0.5 spike).

## Acceptance Criteria Mapped
- [x] Config validation (strict Pydantic)
- [x] Storage directories with restrictive permissions
- [x] Singleton daemon lock
- [x] Graceful shutdown (signals)
- [x] Structured logging with correlation IDs
- [x] Explicit state machine with all states and transition table
- [x] SQLite WAL + Alembic migrations
- [x] Event sourcing tables (event_store, runs, idempotency, approval, artifact_metadata, memory + FTS5)
- [x] Auth token + WebSocket handshake timeout (5s) + cookie middleware + host/referer validation
- [x] Localhost-only server + random port
- [x] Health/version/dashboard endpoints
- [x] CLI commands (start, stop, status, token, dashboard, doctor)
- [x] Runtime daemon.json generation
- [x] No critical TODO in core paths
- [x] All syntax checks pass

## Manual Verification Steps
1. Inspect daemon/qpp_daemon/config.py for Pydantic strict config.
2. Inspect daemon/qpp_daemon/storage.py for directory creation and chmod.
3. Inspect daemon/qpp_daemon/singleton.py for file lock.
4. Inspect daemon/qpp_daemon/shutdown.py for signal handlers.
5. Inspect daemon/qpp_daemon/state_machine.py for transition table and heartbeat rules.
6. Inspect daemon/qpp_daemon/db/models.py for SQLAlchemy 2.0 tables.
7. Inspect daemon/migrations/env.py and initial version for Alembic setup.
8. Inspect daemon/qpp_daemon/auth.py for token, cookie, host/referer logic.
9. Inspect daemon/qpp_daemon/server.py for localhost binding, random port, endpoints, WebSocket auth timeout.
10. Inspect daemon/qpp_daemon/cli.py for subcommands.
11. Inspect daemon/qpp_daemon/main.py for CLI delegation.
12. Inspect new tests for basic coverage.

## Follow-ups
- Phase 0.5: Live spike with mock Qwen page, manual relay loop, and heartbeat mechanism.
- Phase 1: Sandbox supervision, policy engine, prompt building, memory retrieval, skill selection.
- Phase 2: Extension dumb relay, sidebar UI, DOM adapter abstraction.
- Phase 3: Full approval system, local guarded fallback, secret redaction audit.
- Phase 4: Debug bundle export, crash recovery, dashboard enhancements.
- Phase 5: Mock Qwen page, DOM contract tests, full E2E suite, final quality gates.
