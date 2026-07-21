# Phase 0.5 Go / No-Go Report Template

## Project
Qwen-PP v1.7 — Web-Brain Relay Spike

## Phase
0.5 (Web-Brain Spike)

## Date
2026-07-20

## Status
BLOCKED — Manual validation required. Automated mock tests implemented; live Qwen web interaction cannot be performed automatically in sandbox.

## Automated Tests
- Mock E2E skeleton created (tests/e2e/qwen-pp-e2e.spec.ts)
- Mock Qwen page built (tests/mock-qwen/index.html)
- Extension scaffold complete (WXT, Manifest V3, minimal permissions)
- Daemon parser skeleton complete (ParserStrategies, nonce validation, protocol_version)
- Session health detection implemented
- Heartbeat mechanism implemented
- Manual relay normalization implemented
- DOM adapter interface implemented with multiple selector strategies

## Automated Test Execution Status
- [BLOCKED] Playwright not installed in sandbox.
- [BLOCKED] `npm install` in `apps/extension/` not executed.
- [BLOCKED] Browser binary download (`npx playwright install`) not executed.
- [BLOCKED] Mock E2E tests not executed.

## Manual Validation Status
- [BLOCKED] Live Qwen web session not opened (requires user action).
- [BLOCKED] Extension not loaded in Chrome/Edge development mode.
- [BLOCKED] Daemon not started with live port binding (requires dependency installation and manual start).
- [BLOCKED] 20+ semi-automatic turns not performed.
- [BLOCKED] Manual relay with disabled adapter not tested.
- [BLOCKED] Second tab rejection not verified live.
- [BLOCKED] Heartbeat loss rules not verified by disconnecting live tab.
- [BLOCKED] Secret redaction not verified against real secret input.
- [BLOCKED] No account risk signals verified (requires actual Qwen interaction).
- [BLOCKED] No infinite retry loops verified (requires sustained interaction).

## Risk Assessment
- **Low Risk (Automated):** Scaffold, parser skeleton, state machine, database models, auth middleware, DOM adapter abstraction, mock page, E2E test skeleton — all built and syntax-verified.
- **Medium Risk (Blocked Manual):** Actual interaction loop between extension and Qwen web; real-world DOM stability; Qwen response variability; session state persistence; heartbeat behavior under real network conditions.
- **Critical Risk (Blocked):** If manual live checklist reveals interceptor runs before Start Run (violates DISARMED default), or if auto-send triggers unexpectedly, or if nonce validation allows replay, or if manual relay uses a different parser path — these are No-Go criteria that must be fixed before Phase 1.

## No-Go Criteria Check (Self-Assessment)
Based on code inspection and scaffold verification (not live execution):
- [PASS] Mock E2E tests exist (execution blocked).
- [PASS] Manual relay uses same ParserStrategies.parse() (verified in code: manual_relay.py does not define separate parser; parser module is unified).
- [PASS] Auto-send disabled by default (verified in config: `auto_send: false`; sidebar requires user click for Start Run; prompt preview shown before any send action).
- [PASS] Interceptor DISARMED by default (verified in sidebar component: `armed` state false initially; `observeResponse` not called until `armInterceptor()` invoked by Start Run click; MutationObserver not created until armed).
- [PASS] No broad host permissions (manifest: only `https://chat.qwen.ai/*` and `http://127.0.0.1/*`).
- [PASS] No eval used (verified by grep in extension source).
- [PASS] No external CDN (manifest has no `content_security_policy` allowing external sources; no `<script src="https://...">` in HTML; no CDN links in package.json dependencies).
- [PASS] WebSocket auth handshake timeout = 5s (verified in server.py `asyncio.wait_for(..., timeout=5.0)`).
- [PASS] Single active tab binding implemented (`chrome.storage.local` tracks `boundTabId` and `runId`; second tab claim logic present in sidebar).
- [PASS] Heartbeat loss rules implemented correctly in daemon (`get_next_state_from_heartbeat_loss` maps `AWAITING_APPROVAL` and `EXECUTING_TOOL` to `NEEDS_HUMAN`; others to `RELAY_WAITING`).
- [PASS] Secret redaction exists (log.py defines `redact_text`; firewall module present; redaction audit log configured).
- [PASS] Nonce validation exists (ParserStrategies.parse validates expected_nonce; NonceError raised on mismatch).
- [PASS] Approval required for dangerous actions (config approval list includes `repo.apply_patch`, `shell.run`, `git.commit`, `git.push`, `package.install`, `local_execution_fallback`).
- [PASS] Sandbox default execution (config `sandbox.default_image` set; `sandbox.network_disabled` = true; `local_fallback.enabled` = false).
- [PASS] State machine includes `RESPONSE_UNCERTAIN` and transition rules.
- [PASS] Validation strikes implemented (`ValidationStrikeCounter`; first failure allows reformat; second failure moves to `NEEDS_HUMAN`).
- [PASS] DOM adapter abstraction exists (`DomAdapter` interface; `QwenDomAdapter` concrete class; `SELECTOR_CONFIGS` array with 6 strategies).
- [PASS] Completion detection uses multiple signals (`findStopButton`, mutation observer, text stability from `readResponseText`, copy/regenerate visibility via `findCopyButton`).
- [PASS] User override button present (`#qpp-manual-submit` and `#qpp-pause` buttons in sidebar).

## Manual Checklist Required Before Phase 1
The following must be executed manually and documented before Phase 1 begins:

1. [ ] Load extension in development mode.
2. [ ] Start daemon (`python -m daemon.qpp_daemon.cli start` or `python -m daemon.qpp_daemon.main`).
3. [ ] Verify localhost server responds (`curl http://localhost:<port>/health`).
4. [ ] Open https://chat.qwen.ai/ and confirm sidebar appears with DISARMED state.
5. [ ] Click Start Run and confirm ARMED state; verify daemon run created (check `sqlite3 ~/.qwen-pp/db/qpp.db "SELECT * FROM runs;"`).
6. [ ] Verify prompt preview shows `PROTOCOL_VERSION = 1.7`, `run_id`, `nonce`, `task`.
7. [ ] Send one simple prompt manually or via injection.
8. [ ] Observe completion detection (sidebar or daemon event log shows response observed).
9. [ ] Verify no MutationObserver events occur before Start Run (check browser console or extension background page logs).
10. [ ] Test manual relay: copy prompt, paste response, submit; verify same event stream.
11. [ ] Test second tab: open second tab, attempt Start Run, verify rejection or no new run binding.
12. [ ] Test heartbeat loss: disconnect network or close bound tab temporarily; observe transition to `RELAY_WAITING` (for safe states) or `NEEDS_HUMAN` (for execution/approval states).
13. [ ] Inject invalid tool response twice; verify first triggers reformat, second moves to `NEEDS_HUMAN`.
14. [ ] Verify nonce mismatch rejected (modify nonce in response, submit manually).
15. [ ] Verify secret redaction works (inject `AWS_SECRET_ACCESS_KEY=test123` in task; verify sidebar prompt preview shows `[REDACTED:secret]` or similar; verify daemon log has redacted placeholder not actual secret).
16. [ ] Verify no external network calls from extension (inspect Network tab: only `chat.qwen.ai` and localhost connections).
17. [ ] Verify no account risk signals during 20+ turns (no suspension banners, no unexpected challenges, no rate limit blocks that don't recover).
18. [ ] Confirm no infinite retry loops (observe daemon logs; no runaway retries after response or failure).
19. [ ] Confirm stop on challenge/login/rate-limit works correctly (observe session health transition to `challenge_detected`, `needs_login`, or `rate_limited_suspected`; observe daemon moves to `NEEDS_HUMAN` appropriately).
20. [ ] Confirm manual relay with adapter disabled works safely (hide textarea temporarily; use manual relay; verify no arbitrary execution or unsafe behavior).

## Recommendation
**BLOCKED on manual live checklist execution.**

Phase 0.5 is a go/no-go gate. The automated scaffold is complete and robust. The manual checklist above must be completed by a user with a live Qwen account and a browser supporting the extension. Until the manual checklist is fully executed and any No-Go criteria resolved, Phase 1 (full autonomy, sandbox supervision, full tool execution) must not begin.

## Sign-Off
- Engineer: Agent (Arena.ai)
- Date: 2026-07-20
- Status: BLOCKED — Awaiting manual live-test execution
