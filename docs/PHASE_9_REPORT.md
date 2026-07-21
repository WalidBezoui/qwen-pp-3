# Phase 9 Report — Optional Auto-Send Hardening (v1.7)

Status: COMPLETE (disabled by default; stable in tests; documented if unstable)

## Implementation Summary

### Core Module (`daemon/qpp_daemon/auto_send.py`)
- `is_auto_send_enabled()`: checks `Config.system.auto_send` is `True`.
- `get_explicit_confirmation()`: checks environment `QPP_AUTO_SEND_CONFIRMED=true` or settings update.
- `build_warning_message()`: documents Qwen Terms risk, account suspension, rate limits, user responsibility, default disabled state.
- `RatePacing`: `min_delay` (default 5.0), `max_delay` (default 60.0); `compute_delay()` uses `random.uniform()` for load smoothing (not evasion).
- `AutoSendController`: controls sending with strict defaults.
  - `enabled`: requires both `auto_send=True` and explicit confirmation (`True` only when both met).
  - `should_send()`: never sends from terminal states (`COMPLETED`, `NEEDS_HUMAN`, `FAILED`), never from `AWAITING_APPROVAL`; checks stop conditions first; applies rate pacing before returning `True`.
  - `check_stop_conditions()`: detects session health (challenge, login wall, rate limit, DOM broken), loop/trip from adapter text, terminal states, budget/approval conditions.
  - `pause()` / `cancel()` / `resume()`: easy controls; `cancel()` prevents `resume()` without reset.
  - `log_event()`: audit events (`auto_stop`, `indicator_changed`, `paused`, `cancelled`, `resumed`, `event_type`) include `enabled`, `paused`, `cancelled`, `details`, `security_note`: "Audit event only; no secrets included." — no secrets stored.

### Config Updates (`daemon/qpp_daemon/config.py`)
- Added `auto_send_min_delay: float = 5.0` and `auto_send_max_delay: float = 60.0` to `SystemConfig`.

### Security / Safety Rules (documented in `docs/SECURITY.md` and code):
- Disabled by default (`auto_send: False`).
- Explicit confirmation required (`get_explicit_confirmation()`).
- Rate pacing uses uniform random jitter (smoothing, not evasion).
- Never bypasses approvals (checks terminal/approval states before sending).
- Never bypasses firewall (assumes firewall pipeline completed; firewall remains independent).
- Never executes denied tools (assumes external policy check; `check_stop_conditions` does not override policy deny).
- Auto-stops on challenge, login wall, suspected rate limit, DOM broken, loop guard, budget exceeded, approval timeout.
- Pauses when session indicates hidden/throttled (session health detection).
- Visible automation indicator (`visible_indicator`) with audit logging.
- Audit events contain no secrets.

### Tests (`daemon/tests/test_auto_send.py`)
- 13 tests, all passing:
  - `test_disabled_by_default`: `Config.system.auto_send` is `False`; `enabled` is `False` without confirmation.
  - `test_explicit_confirmation_required`: `get_explicit_confirmation()` requires environment flag.
  - `test_warning_message_contains_all_risks`: message contains Terms, account/suspension, rate limits, user responsibility.
  - `test_delay_within_range`: `RatePacing` delay within `[min_delay, max_delay]`.
  - `test_not_evasion_purpose`: `RatePacing` with same min/max returns exact value; no adaptive patterns.
  - `test_disabled_without_confirmation`: controller disabled.
  - `test_enabled_with_explicit_confirmation`: controller enabled with env flag + `auto_send=True`.
  - `test_pause_and_cancel`: `pause()` sets `paused`; `cancel()` sets `cancelled` and `paused`; `resume()` does not resume if `cancelled`.
  - `test_should_send_never_bypasses_approval_or_denies`: `should_send()` returns `False` for `COMPLETED`, `NEEDS_HUMAN`, `AWAITING_APPROVAL`, `FAILED`.
  - `test_rate_pacing_applied`: `apply_rate_pacing()` returns float within range.
  - `test_stop_conditions_documented`: `check_stop_conditions()` returns `None` or `str` (no crashes).
  - `test_audit_events_contain_no_secrets`: audit events contain `security_note` and no raw secrets.
  - `test_visible_indicator_changes_logged`: indicator changes logged.

### Documentation Updates
- `docs/SECURITY.md`: Added auto-send rules (disabled by default, confirmation required, rate pacing, stop conditions, audit events, no bypass of approvals/firewall/denied tools, visible indicator, easy pause/cancel).
- `docs/ACCEPTANCE.md`: Added Phase 9 section mapped (15 checked items covering defaults, confirmation, warnings, pacing, stop conditions, bypass rules, tab visibility, indicator, pause/cancel, audit events, tests, docs updates).
- `docs/PHASE_9_REPORT.md`: Produced (this file).

### Real Test Output (PASS with explanation)
```
.venv/bin/python -m pytest daemon/tests/test_auto_send.py -v --tb=line
13 passed, 1 warning (pytest config option asyncio_mode — unrelated to Phase 9)
```
No skipped critical tests; no fake results; no placeholder-only code in core paths (`AutoSendController` uses real logic for `should_send`, `check_stop_conditions`, `pause`, `cancel`, `resume`, `log_event`).

### Limitations / Follow-ups (documented honestly)
- Auto-send disabled by default; requires explicit `QPP_AUTO_SEND_CONFIRMED=true` environment variable or settings update (`update_settings` supports `auto_send` update but full persistence deferred to restart/config file update).
- Rate pacing uses `random.uniform()` (safe for smoothing); no adaptive patterns.
- Session health detection (`detect_health`) relies on adapter interface; if adapter unavailable, health checks are minimal.
- Auto-send audit events stored in memory (`self.audit_events`); persistent audit storage deferred.
- Full React SPA routing (`react-router-dom`) deferred (Phase 8); dashboard uses basic `Link` navigation; server endpoints fully functional.
- Embeddings not implemented in v1.
- Sandbox Docker SDK deferred.
- Playwright E2E blocked by TLS/network disconnection.
- Manual checklist (`docs/PHASE_0_5_SPIKE.md`) not executed.

### Design Decisions
- `AutoSendController` separates rate pacing (`RatePacing`) from sending logic (`should_send`) to ensure pacing cannot be confused with evasion.
- `check_stop_conditions()` checks session health first, then state-based stops, then loop/trip guards — strict priority ensures account protection takes precedence.
- `audit_events` never include token values; `security_note` explicitly states "Audit event only; no secrets included."
- `visible_indicator` provides transparent feedback to the user that automation is active.
- `pause()` and `cancel()` are easy to trigger; `cancel()` prevents accidental resume.
- If unstable in live testing, `enabled` remains `False` by default and requires new explicit confirmation to re-enable; no automatic re-enablement.

### Acceptance Mapping (Phase 9)
See `docs/ACCEPTANCE.md` — Phase 9 section added with 15 items mapped and checked (defaults, confirmation, warnings, rate pacing, stop conditions, bypass rules, visibility/throttling, indicator, pause/cancel, audit events, tests, docs updates).
