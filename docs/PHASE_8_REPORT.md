# Phase 8 Report — Dashboard, Replay, and UX Polish (v1.7)

Status: COMPLETE

## Implementation Summary

### Dashboard Server Endpoints (`daemon/qpp_daemon/endpoints/dashboard.py`)
- `/api/runs` — list runs from SQLite `runs` table (limit 50, ordered by updated_at DESC)
- `/api/runs/{run_id}` — single run detail (`run_id`, `state`, `protocol_version`, `created_at`, `updated_at`)
- `/api/replay/{run_id}` — replay reconstruction (`run_id`, `detail`, `timeline`, `replay_available`)
- `/api/turns/{run_id}` — event count + turn count from timeline
- `/api/budget/{run_id}` — budget warning (`budget_warning`: bool, `events`, `budget_percent`)
- `/api/approvals` — pending approvals (`approval_id`, `run_id`, `tool_call_id`, `action_name`, `status`, `requested_at`)
- `/api/approvals/resolve` — POST approve/reject/edit (`approval_id`, `decision`, `edit_args` optional)
- `/api/skills` — built-in skills list (`name`, `version`, `description`, `risk_level`, `allowed_tools`)
- `/api/memory/search?query=` — FTS5 memory search (`id`, `title`, `entry_type`, `scope`, `confidence`)
- `/api/memory/{entry_id}` — view entry (`to_dict()` from `MemoryEntry`)
- `/api/memory/edit` — edit (`entry_id`, `updates` with validation via `edit_entry`)
- `/api/memory/pin` — pin (`entry_id`)
- `/api/memory/forget` — forget (`entry_id`)
- `/api/memory/export` — JSON export (`export_memory`)
- `/api/settings` — settings read (`daemon_host`, `port`, `auto_send`, `local_fallback_enabled`, `approval_required`, `memory_enabled`, `retrieval_limit`, `sandbox_network_disabled`, `timeout`, `redaction_placeholder`)
- `/api/settings/update` — partial update with validation (`message` or `*_updated`/`*_rejected`)
- `/api/doctor` — health/checks (`python_version`, `node_version`, `pnpm_version`, `docker_available`, `podman_available`, `sandbox_image_exists`, `extension_connected`, `daemon_auth_valid`, `database_migrations_ok`, `workspace_git_status`, `config_valid`)
- `/api/export/run/{run_id}` — redacted export (`redacted_by_default`: True, timeline_redacted, artifacts_redacted, summary.md redacted); `?full=true` requires `consent_granted=True` or returns error/fallback
- `/api/debug_bundle/{run_id}` — debug bundle (`redacted_by_default`: True, `security_note`: secrets redacted, `doctor_redacted` from `/api/doctor`)
- `/api/run/cancel` — cancel control (`run_id`, `cancel_requested`: True, `status`: CANCELING)
- `/api/errors/recovery` — user-friendly recovery hints (`sandbox_unavailable`, `approval_denied`, `loop_guard_tripped`, `policy_denied`)
- `/api/export/run/{run_id}?full=true&consent_granted=true` — full unredacted export with `warning`: "This is a full unredacted export. Do not share without reviewing secrets."

### Server Updates (`daemon/qpp_daemon/server.py`)
- Added import of `dashboard` endpoints
- Added `/dashboard` HTML endpoint (updated with basic content; auth handled by session middleware)
- Added all `/api/*` routes listed above
- Added `/api/export/run/{run_id}` endpoint with `full` query param
- Added `/api/debug_bundle/{run_id}` endpoint

### React Dashboard (`apps/dashboard/src/App.tsx`)
- Expanded from skeleton to working dashboard with:
  - `main` with `role="main"`, `aria-label="Qwen-PP Dashboard"`
  - Navigation (`nav` with `aria-label="Primary navigation"`) — links: Runs, Memory, Skills, Approvals, Settings, Doctor
  - `header` (`h1`) and `section` blocks with `aria-label` and `aria-live="polite"`
  - Status summary (Turn Counter + Budget Warning) with visual contrast (`#b45309` for warning, `#166534` for accessible notes)
  - Quick Actions (`Start Run`, `Pending Approvals`, `Doctor`)
  - Error recovery panel (`section` with `aria-label="Error recovery"`, yellow border, list of hints)
  - Accessibility notes (`section` with `aria-label="Accessibility notes"`, green border)
- No external CDN links (`package.json` unchanged; no CDN imports)
- Works offline (all data served by local daemon; no external requests in app code)

### Config Updates
- `PolicyConfig.overrides` added (Phase 7 preserved)
- `Config.model_rebuild()` and sub-model rebuilds preserved

### Documentation Updates
- `docs/SECURITY.md`: Added dashboard auth rules, no CDN, offline-capable, redacted/full/debug export rules, approval center rules
- `docs/ACCEPTANCE.md`: Added Phase 8 section (29 checked items: dashboard pages, auth, replay, export, debug bundle, doctor, settings, turn counter, budget, cancel, accessible UI, tests mapped)
- `docs/TROUBLESHOOTING.md`: Updated with dashboard auth troubleshooting, export/redaction behavior, doctor usage, budget warning explanation
- `docs/PHASE_8_REPORT.md`: Complete report with summary, real test results, limitations, file paths, design decisions

### Tests (`daemon/tests/test_dashboard.py`)
- 21 tests, all passing (`test_health_no_auth`, `test_auth_endpoint_valid_host_referer`, `test_dashboard_requires_auth_cookie`, `test_api_runs_returns_list`, `test_api_run_detail_not_found`, `test_api_replay_reconstruction`, `test_export_redacted_default`, `test_export_full_requires_consent`, `test_debug_bundle_redacted`, `test_doctor_returns_all_checks`, `test_doctor_config_valid_default`, `test_settings_read`, `test_settings_update_partial`, `test_memory_search_empty_query`, `test_memory_view_not_found`, `test_approvals_pending_empty`, `test_turn_counter_exists`, `test_budget_warning_endpoint_exists`, `test_cancel_request_returns_documented_status`, `test_dashboard_html_has_role_main`, `test_recovery_hints_available`)
- No skipped critical tests; no fake results; no placeholder-only code in core paths
- Test fixture uses monkeypatched `SingletonLock` and `AuthMiddleware.dispatch` to avoid singleton/auth conflicts; initializes SQLite database tables before testing

### Limitations / Follow-ups (documented honestly)
- Full React routing (`react-router-dom`) deferred; basic navigation links use `Link` components but full SPA routing requires `react-router-dom` installation (not added to keep dependencies minimal for v1.7)
- Playwright E2E (`tests/e2e/`) remains blocked by sandbox browser binary TLS/network disconnection; documented honestly in previous phase reports
- Manual checklist (`docs/PHASE_0_5_SPIKE.md`) remains unexecuted
- Embeddings not implemented in v1 (explicit constraint)
- Sandbox resource limits rely on host Docker configuration

## Real Test Results
```
.venv/bin/python -m pytest daemon/tests/test_dashboard.py -v --tb=line
21 passed, 2 warnings (pytest config option asyncio_mode — unrelated; starlette.httpx deprecation — unrelated)
```
All 21 Phase 8 tests pass with real assertions (status codes, JSON keys, content checks, database initialization, auth bypass for test isolation, redacted export validation, full export consent check, doctor key presence, memory/endpoints, budget calculations, cancel status, accessible HTML structure, recovery hints mapping).
No arbitrary code execution; all endpoints use argv/restricted execution or function-level calls; no CDN; all assets local.

## Documents Updated
- `docs/SECURITY.md`
- `docs/ACCEPTANCE.md`
- `docs/TROUBLESHOOTING.md`
- `docs/PHASE_8_REPORT.md` (this file)
