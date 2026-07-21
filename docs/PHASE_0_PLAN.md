# Phase 0 Implementation Plan — Core Daemon

## Chunk 1: Config + Storage
- daemon/qpp_daemon/config.py
- daemon/qpp_daemon/storage.py
- Tests for config validation and storage creation

## Chunk 2: Database + Migrations
- daemon/migrations/env.py (Alembic)
- daemon/migrations/script.py.mako
- daemon/migrations/versions/initial.py (all tables)
- daemon/qpp_daemon/db/models.py (SQLAlchemy 2.0)
- daemon/qpp_daemon/db/session.py
- Tests for DB creation

## Chunk 3: Logging + Singleton + Graceful Shutdown
- daemon/qpp_daemon/log.py
- daemon/qpp_daemon/singleton.py
- daemon/qpp_daemon/shutdown.py
- Tests

## Chunk 4: State Machine
- daemon/qpp_daemon/state_machine.py
- Tests

## Chunk 5: Auth
- daemon/qpp_daemon/auth.py
- Tests

## Chunk 6: Server
- daemon/qpp_daemon/server.py
- daemon/qpp_daemon/endpoints/ (health, version, dashboard skeleton)
- Tests

## Chunk 7: CLI
- daemon/qpp_daemon/cli.py (expanded)
- daemon/qpp_daemon/main.py (expanded with server start/stop)
- Tests

## Chunk 8: Final Verification
- All syntax checks pass
- All new tests pass
- No critical TODO in core paths
- Acceptance criteria mapped
- Manual verification steps listed
