# Security Model v1.7

## Threat Model
- Single personal user on one machine.
- No multi-tenant isolation needed beyond sandbox per tool execution.
- Main risks: prompt injection, secret leakage, destructive tool execution, DOM contract breakage causing unsafe parsing.

## Defenses
- Extension is dumb (no parsing, no policy, no execution).
- Daemon owns all smart logic.
- Nonce validation per turn prevents replay / injection.
- Schema validation on all IPC messages.
- Policy checks before execution.
- Secret redaction in outbound prompts, logs, memory, artifacts, debug bundles.
- Sandbox: non-root, read-only root, no secret mounts, network disabled by default, resource limits.
- Local fallback: disabled by default; allowlist-first; approval-required; clearly warned.
- Auth: localhost-only, random port, token auth, WebSocket handshake timeout, dashboard OTP-to-cookie (HttpOnly SameSite=Strict), host/origin/referer validation, no token in long-lived URL.
- Fail-closed: unknown tools, invalid schemas, nonce mismatches, missing policy metadata, broken DOM contracts do not result in unsafe execution.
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
- Auto-send (`daemon/qpp_daemon/auto_send.py`): disabled by default (`auto_send: False`); requires explicit user confirmation (`QPP_AUTO_SEND_CONFIRMED=true` or settings update with full awareness); never bypasses approvals, firewall, or policy denies; rate pacing (`min_delay`/`max_delay`) uses randomized jitter for load smoothing (not evasion); automatic stop conditions (challenge detected, login wall, suspected rate limit, DOM broken, approval needed, loop guard, budget exceeded); audit events logged without secrets; visible automation indicator (`visible_indicator`); easy pause/cancel (`pause()` / `cancel()`); does not resume after cancel without reset.
- No telemetry, no external CDN, no analytics, no headless browser in production v1.
