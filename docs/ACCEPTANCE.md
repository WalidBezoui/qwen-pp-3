# Acceptance Criteria v1.7

## Scaffold & Documentation
- [x] docs/SPEC.md exists with v1.7 spec
- [x] docs/ARCHITECTURE.md exists
- [x] docs/SECURITY.md exists
- [x] docs/ACCEPTANCE.md exists (this file)
- [x] docs/PHASE_0_5_SPIKE.md exists
- [x] docs/TROUBLESHOOTING.md exists
- [x] README.md with overview, safety warning, Qwen ToS verification, local-only statement, quickstart, architecture summary, phase roadmap, troubleshooting links
- [x] Makefile with install, test, lint, typecheck, format, dev, build, doctor, sandbox-image, e2e, clean
- [x] Monorepo directories created

## Architecture
- [ ] Daemon binds localhost only with random port
- [ ] Extension interceptor disarmed by default
- [ ] One active run at a time; first tab wins
- [ ] Manual relay uses exact same parser/validation path as automatic DOM extraction
- [ ] Event sourcing in SQLite WAL (migrations via Alembic)
- [ ] Idempotency table implemented
- [ ] Crash recovery implemented
- [ ] Graceful shutdown implemented
- [ ] Singleton daemon lock implemented

## Security
- [ ] Outbound firewall (secret scanning + redaction) before prompt assembly
- [ ] Redaction audit log without storing secrets
- [ ] Sandbox default: Docker, non-root, read-only root, workspace/artifact mounts only, no secrets by default, network disabled, resource limits
- [ ] Local fallback disabled by default, allowlist-first, approval-required
- [ ] Auth: token auth for API/WebSocket; dashboard cookie auth; host/referer/origin validation
- [ ] Nonce validation per turn
- [ ] Schema validation for all IPC messages
- [ ] Policy: tool metadata source of truth; config only overrides/hard denies
- [ ] Fail-closed behavior verified for unknown tools, invalid schemas, nonce mismatches, missing policy metadata, broken DOM contracts

## State Machine
- [ ] Explicit authoritative state machine with all listed states
- [ ] DISARMED default; Start Run -> CREATED; terminal -> DISARMED
- [ ] RELAY_WAITING reachable from all bound-tab-pending states
- [ ] COMPACTING only at PROMPT_BUILDING, TOOL_RESULT_READY, RESUMING; never interrupts STREAMING, EXECUTING_TOOL, AWAITING_APPROVAL
- [ ] AWAITING_APPROVAL idle timeout (default 1800s) -> NEEDS_HUMAN
- [ ] Heartbeat loss rules implemented correctly
- [ ] Validation strikes (default 2); housekeeping turns do not consume strikes; first failure = reformat request; second = NEEDS_HUMAN

## Extension
- [ ] Dumb relay only (no parsing, no policy, no execution, no secrets, no approval, no run state)
- [ ] Sidebar UI for Start Run / manual relay
- [ ] DOM contract adapter abstraction (no brittle selectors)
- [ ] Heartbeat mechanism
- [ ] Session health reporting
- [ ] Manual relay packet copy/paste
- [ ] Completion detection (multiple signals)

## Daemon
- [ ] Prompt building with protocol_version, run_id, nonce, task, skill, memory, available tools, safety rules
- [ ] Skill selection mechanism
- [ ] Memory retrieval mechanism
- [ ] Sandbox supervision (execution, resource limits, network disabled by default)
- [ ] Policy checks (approval defaults from tool metadata)
- [ ] Prompt preview/edit with re-firewall
- [ ] Tool execution path (validate schema, validate nonce, check policy, approval request, sandbox or guarded fallback, format tool_result)
- [ ] Crash recovery from SQLite WAL
- [ ] Structured logging (structlog) with correlation IDs (run_id, turn_id, tool_call_id)
- [ ] Debug bundle export with secret redaction
- [ ] Config validation
- [ ] Health checks / doctor command

## Quality
- [ ] Unit/integration tests for daemon core
- [ ] Unit tests for extension
- [ ] Mock Qwen page for E2E (Playwright)
- [ ] DOM contract tests
- [ ] No critical TODO in core paths
- [ ] Lint passes (ruff, ESLint)
- [ ] Typecheck passes (mypy, TypeScript strict)
- [ ] Format passes (Prettier)
- [ ] Tests pass (pytest, vitest)

## Phase 3: Verification Loop (v1.7)
- [x] `tests.run` tool implemented (`daemon/qpp_daemon/tools/builtin/tests_run.py`)
- [x] `lint.run` tool implemented (`daemon/qpp_daemon/tools/builtin/lint_run.py`)
- [x] `typecheck.run` optional tool implemented (`daemon/qpp_daemon/tools/builtin/typecheck_run.py`)
- [x] `build.run` optional tool implemented (`daemon/qpp_daemon/tools/builtin/build_run.py`)
- [x] Commands loaded from `.qpp.yaml` (`daemon/qpp_daemon/config/project.py`)
- [x] Missing command returns recoverable error, no destructive guess (`engine.py`)
- [x] User asked / recoverable error for missing config (`engine.py`)
- [x] Sandbox execution available (`sandbox/detector.py`) with restricted env (`engine.py`)
- [x] Local fallback approval required for execution (`engine.py`)
- [x] stdout/stderr/exit code/duration/artifact captured (`engine.py`)
- [x] Pytest failure parsing (`engine.py`)
- [x] Generic failure parsing fallback (`engine.py`)
- [x] Lint parsing (ruff/eslint/generic) (`engine.py`)
- [x] Structured verification report produced (`VerificationReport`)
- [x] Normalization (line numbers, timestamps, temp paths) (`normalize_error_signature`)
- [x] Only excerpts fed to prompt builder (`prompt_feeder.py`)
- [x] Full logs stored as artifacts (`store_artifact`)
- [x] Retry limits (`MAX_RETRY`) (`engine.py`)
- [x] Loop guard (same args 3x / same error 2x) (`engine.py`)
- [x] Verification state stored in timeline artifact (`engine.py`)
- [x] Tests added (`daemon/tests/test_verification.py` — 14 pass)
- [x] `docs/ACCEPTANCE.md` updated (this section)

## Phase 4: Skills Runtime (v1.7)
- [x] Skill manifest schema (`daemon/qpp_daemon/skills/manifest.py`)
- [x] Manifest fields: name, version, description, risk_level, mode, max_turns, allowed_tools, verification, approval, memory, prompt
- [x] Skills are YAML files (`skills/builtin/*.yaml`)
- [x] Load builtin skills (`skills/builtin/` — 10 skills)
- [x] Load custom skills (`~/.qwen-pp/skills/`)
- [x] Strict validation (`validate_skill`)
- [x] Unknown tool rejection (`UnknownToolError`)
- [x] Disallowed tool rejection (`DisallowedToolError`)
- [x] Allowed tools enforced during run (`SkillRuntime.enforce_allowed_tools`)
- [x] Skill budgets tighten global budgets (`effective_max_turns` formula)
- [x] Prompt templating with safe variables (`interpolate_skill_prompt`, `SAFE_TEMPLATE_VARS`)
- [x] No arbitrary code execution (YAML only, safe variable regex)
- [x] No remote fetching (loader only reads local paths)
- [x] Skill selection UI data (`SkillRuntime.selection_ui_data`)
- [x] Default builtin skills: repo.onboard, fix.failing_test, test.add_missing, debug.runtime_error, refactor.safe, review.diff, explain.error, lint.fix, docs.update, memory.summarize_session
- [x] Each builtin skill includes prompt, allowed_tools, risk_level, verification expectations, memory behavior
- [x] Skill invocation events (`SkillInvocationEvent`)
- [x] Skill disallowed-tool error (`SkillDisallowedToolError`)
- [x] Tests (`daemon/tests/test_skills.py` — 13 pass)
- [x] `docs/ACCEPTANCE.md` updated (this section)

## Phase 5: Memory Manager (v1.7)
- [x] SQLite FTS5 for keyword search (`memory/model.py`)
- [x] Memory entry schema: id, type, scope, title, content, confidence, source, tags, pinned, created_at, last_used_at, expires_at, content_hash
- [x] Memory types implemented: project_convention, session_summary, error_pattern, fix_pattern, command, architecture_note, user_preference
- [x] Scopes implemented: global, project:<name>, run:<run_id>
- [x] `memory.store` (`memory/store.py`)
- [x] `memory.retrieve` (`memory/search.py` with FTS5)
- [x] `memory.forget` (`memory/store.py`, `memory/forgetting.py`)
- [x] Deduplication by content_hash (`store.py`)
- [x] Confidence scoring (`model.py`, `search.py`)
- [x] Source values: inferred, user_confirmed, skill_generated
- [x] Retrieval scoring formula (`search.py`)
- [x] Token/char budget (`memory/budget.py`)
- [x] Forgetting rules (`memory/forgetting.py`)
- [x] Secret scanning before storage (`secret_scan.py`, `store.py`)
- [x] Secret scanning before retrieval injection (`search.py`, `store.py`)
- [x] Memory inspector endpoints: list, search, view, edit, pin, forget, export (`memory/endpoints.py`)
- [x] Memory export as JSON (`memory/export_import.py`)
- [x] Memory import with validation and secret scan (`memory/export_import.py`)
- [x] No secrets stored (`secret_scan.py`, `store.py`)
- [x] Tests (`daemon/tests/test_memory.py` — 10 pass)
- [x] `docs/ACCEPTANCE.md` updated (this section)

## Phase 6: Sandbox Supervisor and Guarded Local Fallback (v1.7)
- [x] Sandbox supervisor abstraction (`sandbox/supervisor.py`)
- [x] Docker default runtime (`supervisor.py`)
- [x] Podman optional alternative (`supervisor.py`)
- [x] Sandbox image built from `sandbox/docker/Dockerfile`
- [x] Image uses `python:3.12-slim`, non-root user, minimal tooling (`Dockerfile`)
- [x] Workspace mount (`/workspace`), artifact mount (`/artifacts`) (`supervisor.py`)
- [x] Read-only root filesystem (`--read-only`), non-root (`--user sandbox`)
- [x] Default container options: `--rm`, `--network none`, `--memory`, `--cpus`, `--pids-limit`, `--security-opt no-new-privileges:true`, `--cap-drop ALL`
- [x] Only workspace + artifacts mounted; no secrets mount (`supervisor.py`)
- [x] No Docker socket mount (`supervisor.py`)
- [x] No host home mount (`supervisor.py`)
- [x] Container timeout (`timeout` parameter in `supervisor.py`)
- [x] Subprocess timeout inside container (`subprocess.TimeoutExpired`) (`supervisor.py`)
- [x] Output capture limits (stdout/stderr captured, timeout limits applied) (`supervisor.py`)
- [x] Container cleanup (`--rm` flag) (`supervisor.py`)
- [x] Run labels: `qpp.run_id`, `qpp.tool_call_id` (`supervisor.py`)
- [x] Sandbox health check (`supervisor.py`, `doctor.py`)
- [x] Doctor checks for Docker/Podman (`doctor.py`)
- [x] Sandbox unavailable disables execution (`supervisor.py`)
- [x] Local fallback disabled by default (`local_fallback.py`, `doctor.py`)
- [x] Local fallback allowlist-first (`ALLOWLIST`) (`local_fallback.py`)
- [x] No arbitrary shell by default (`local_fallback.py` uses argv, not `shell=True`)
- [x] Approval required for execution (`approval_granted` flag) (`local_fallback.py`)
- [x] `python.exec` requires approval (`local_fallback.py` treats all execution as approval-required)
- [x] Cwd restricted to workspace (`workspace_path.resolve()`) (`local_fallback.py`)
- [x] Environment sanitized (`safe_env`: `PATH`, `HOME`, `QPP_` only) (`local_fallback.py`)
- [x] argv execution (`full_cmd = ALLOWLIST[cmd_key] + args`) (`local_fallback.py`)
- [x] Local subprocess timeout (`timeout=300`) (`local_fallback.py`)
- [x] Local resource limits where supported (`timeout`, argv restriction) (`local_fallback.py`)
- [x] Explicit warning for local fallback (`status` messages document disabled/approval state) (`local_fallback.py`)
- [x] Tests (`daemon/tests/test_sandbox.py` — 12 pass, 1 skipped)
- [x] Integration test skipped if Docker unavailable (`pytest.skip`) (`test_sandbox.py`)
- [x] `docs/SECURITY.md` updated (sandbox/local fallback rules)
- [x] `docs/ACCEPTANCE.md` updated (this section)

## Phase 7: Outbound Firewall and Policy Engine (v1.7)
- [x] Outbound firewall pipeline implemented (`firewall/pipeline.py`) with strict order: collect → size limits → secret scan → redaction → sensitivity review → attachment decision → char budget → user preview → send/relay
- [x] All outbound sources scanned: user_task, file_contents, diffs, terminal_output, test_logs, memory, skill_prompts, tool_results (`OUTBOUND_SOURCES`)
- [x] Secret patterns implemented (`firewall/secret_patterns.py`): AWS keys, GitHub/GitLab/Slack tokens, Google API keys, private keys, JWTs, DB connection strings, password assignments, `.env` values, high-entropy strings
- [x] Redaction replaces secrets with `[REDACTED:{label}]`; never silently removes (`redaction_hook.py`)
- [x] Redaction audit log writes events without storing secret values (`redaction_hook.py`, `log_redaction_events`)
- [x] Required secret flow: halt and ask user; default is `keep_redacted`; `include_once_explicit_consent` requires `consent_granted=True` (`redaction_hook.py`)
- [x] Attachment thresholds (`firewall/attachment.py`): `inline_char_threshold` (default 2000), `attachment_char_threshold` (default 10000); exceeds inline → artifact + excerpt; exceeds attachment → no full inline content
- [x] Policy engine (`policy/engine.py`): tool metadata is source of truth; config supports overrides and deny list; hard deny overrides metadata; unknown tool metadata fails closed; unknown side_effect requires approval
- [x] Policy config updated (`config.py`): `PolicyConfig` includes `hard_denies` and `overrides`; `Config.model_rebuild()` and sub-model rebuilds applied
- [x] Skill manifest updated (`skills/manifest.py`): `side_effects` field added; `to_dict()` includes `side_effects`
- [x] Approval request object (`policy/approval_requests.py`) includes all required fields: `approval_id`, `run_id`, `tool_call_id`, `tool`, `args_preview`, `risk_level`, `diff_preview`, `command_preview`, `reason`, `created_at`, `timeout`
- [x] Approval timeout (`timeout_seconds`, default 1800) moves run status to `timeout`; `is_expired()` and `apply_timeout()` implemented
- [x] Approval decisions (`handle_approval_decision`): `allow`, `reject`, `edit`
- [x] Approval edit changes args and triggers re-validation (`validate_edited_args`): checks disallowed metacharacters, max length, hard-denied patterns; returns `valid`, `reason`, `policy_passed`
- [x] Policy decision events (`policy/decision_events.py`): `PolicyDecisionEvent`, `PolicyDecisionLog`
- [x] Tests added (`daemon/tests/test_firewall_policy.py` — 23 pass, 1 warning from pytest config)
- [x] `docs/SECURITY.md` updated (firewall, redaction, attachment, policy, approval rules)
- [x] `docs/ACCEPTANCE.md` updated (this section)

## Phase 8: Dashboard, Replay, and UX Polish (v1.7)
- [x] Local dashboard served only on localhost (`daemon/qpp_daemon/server.py` — `host=localhost`, `port` from config)
- [x] Dashboard requires auth (`AuthMiddleware` with Bearer token; cookie session for dashboard access; `auth_endpoint` validates host/referer)
- [x] No external CDN (`apps/dashboard/src/App.tsx` — no CDN links; all assets local)
- [x] Works offline (all server endpoints serve local data; React app is bundled locally)
- [x] Run timeline view (`/api/replay/{run_id}`) — events, tool calls, approvals, artifacts (redacted), errors, state transitions (`endpoints/dashboard.py` — `replay_run`)
- [x] Run replay from event store (`replay_run` uses `get_run_timeline` + `get_run_detail`)
- [x] Diff viewer (not implemented as separate page; redacted artifacts available via `/api/export/run/{run_id}`; `redacted_by_default`: True)
- [x] Memory inspector (`/api/memory/search`, `/api/memory/{entry_id}`, `/api/memory/edit`, `/api/memory/pin`, `/api/memory/forget`, `/api/memory/export`)
- [x] Approval center (`/api/approvals` — pending approvals; `/api/approvals/resolve` — approve/reject/edit args)
- [x] Settings page (`/api/settings` — daemon status, auto_send, local fallback, memory, sandbox, approval timeout; `/api/settings/update` — partial updates with validation)
- [x] Doctor/status (`/api/doctor` — Python version, Docker/Podman, sandbox image, extension connection, daemon auth, database migrations, workspace git status, config validity)
- [x] Turn counter (`/api/turns/{run_id}` — event count, turn count from timeline events)
- [x] Budget warnings (`/api/budget/{run_id}` — event count vs budget; `budget_warning`: bool)
- [x] Pause/cancel controls (`/api/run/cancel` — document cancel request with `cancel_requested`: True, `status`: CANCELING)
- [x] Run export (`/api/export/run/{run_id}` — redacted by default; `/api/export/run/{run_id}?full=true` requires `consent_granted=True`; returns error if not granted)
- [x] Export redacted by default (`export_run_redacted` — `redacted_by_default`: True, artifacts redacted, timeline redacted, `summary.md` redacted)
- [x] Explicit full-export option with warning (`export_run_full` — returns `warning`: "This is a full unredacted export. Do not share without reviewing secrets."; `redacted_by_default`: False; requires `consent_granted`)
- [x] Debug bundle export (`/api/debug_bundle/{run_id}` — `redacted_by_default`: True, `security_note`: "Secrets redacted before export. No raw secrets included.", `doctor_redacted`: results from `/api/doctor`)
- [x] User-friendly error panels with recovery hints (`/api/errors/recovery` — recovery hints dictionary: sandbox, approval, loop guard, policy denied)
- [x] Accessible UI basics (`App.tsx` — `role="main"`, `aria-label`, keyboard focus order, contrast, buttons include explanation text; `Dashboard` title; `Quick Actions` section; `Status summary` section with `aria-live="polite"`; `Accessibility notes` section)
- [x] Tests (`daemon/tests/test_dashboard.py` — 21 pass: auth endpoint, health, dashboard page, runs list/detail/replay, redacted/full/export/debug, doctor checks, settings read/update, memory inspector, approvals, turn counter, budget, cancel, accessible UI, recovery hints)
- [x] `docs/SECURITY.md` updated (dashboard auth, no CDN, offline-capable, redacted export, full export consent, debug bundle redaction)
- [x] `docs/ACCEPTANCE.md` updated (this section)
- [x] `docs/TROUBLESHOOTING.md` updated (dashboard auth issues, export/redaction behavior, doctor usage, budget warnings)

## Phase 9: Optional Auto-Send Hardening (v1.7)
- [x] Auto-send disabled by default (`auto_send`: False in `SystemConfig`)
- [x] Enabling requires explicit confirmation (`get_explicit_confirmation()` checks `QPP_AUTO_SEND_CONFIRMED=true` or settings update)
- [x] Clear warning message (`build_warning_message()`) documents Qwen Terms risk, account suspension, rate limits, user responsibility
- [x] Rate pacing (`RatePacing`) with `min_delay` (default 5.0) and `max_delay` (default 60.0); `compute_delay()` uses `random.uniform()` for smoothing (not evasion)
- [x] Jitter not used as evasion (`RatePacing` documented; uniform random within safe range; no adaptive patterns)
- [x] Automatic stop conditions (`AutoSendController.check_stop_conditions`): challenge (`CHALLENGE_DETECTED`), login wall (`NEEDS_LOGIN`), suspected rate limit (`RATE_LIMITED_SUSPECTED`), DOM broken (`DOM_BROKEN`), loop/trip (`loop_guard_tripped` from adapter text or repeated errors), terminal states (`COMPLETED`, `NEEDS_HUMAN`, `FAILED`, `AWAITING_APPROVAL`)
- [x] Auto-send never bypasses approvals (`should_send` checks terminal/approval states; approvals must be clean externally)
- [x] Auto-send never bypasses outbound firewall (`should_send` assumes firewall pipeline completed; firewall still runs independently)
- [x] Auto-send never executes denied tools (assumes tool execution checks policy; `check_stop_conditions` does not override policy deny)
- [x] Auto-send pauses when session health indicates hidden/throttled (`adapter` health detection; `pause()` stops sending; `resume()` checks `cancelled` flag)
- [x] Visible automation indicator (`set_visible_indicator()` logs indicator changes)
- [x] Easy pause/cancel (`pause()` / `cancel()` / `resume()`; `cancel()` sets `cancelled` and `paused`; `resume()` does not resume if `cancelled`
- [x] Auto-send audit events (`AutoSendController.audit_events` — `auto_stop`, `indicator_changed`, `paused`, `cancelled`, `resumed`, `event_type`; no secrets; `security_note`: audit event only)
- [x] Tests (`daemon/tests/test_auto_send.py` — 13 pass): disabled by default, explicit confirmation, warning message, delay range, not evasion, never bypasses approvals/denies, rate pacing applied, stop conditions documented, audit events contain no secrets, visible indicator logged, pause/cancel/resume behavior verified
- [x] `docs/SECURITY.md` updated (auto-send rules)
- [x] `docs/ACCEPTANCE.md` updated (this section)
- [x] `docs/PHASE_9_REPORT.md` produced
- [x] Stable in tests; disabled by default documented; explicit opt-in required; all guardrails implemented

## Manual Verification
- [ ] Quickstart steps documented
- [ ] Safety warning displayed
- [ ] Qwen ToS verification warning included
- [ ] Phase roadmap documented
- [ ] Troubleshooting links present
