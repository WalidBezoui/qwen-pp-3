# Troubleshooting v1.7

## Common Issues
- **Run stuck in AWAITING_BRAIN**: check heartbeat; tab may have lost; try manual relay.
- **Nonce mismatch**: response from wrong turn or replay; check run_id and session_nonce.
- **Policy denied**: tool requires approval by default; approve in dashboard or sidebar.
- **Sandbox error**: Docker image not built or network disabled; verify sandbox-image target.
- **Secret redacted in log**: expected behavior; audit log confirms redaction without storing secret.
- **Heartbeat loss**: transition depends on current state; EXECUTING_TOOL or AWAITING_APPROVAL -> NEEDS_HUMAN; others -> RELAY_WAITING.

## Recovery Hints
- Use `make doctor` to check daemon health, auth, migrations.
- Check SQLite event table for state history (`daemon/migrations`).
- Export debug bundle (redacted) for troubleshooting.
- Verify Qwen ToS compliance manually.
