# Phase 0.5 Spike — Web-Brain Relay Validation

## Purpose
Prove that Qwen-PP can reliably relay prompts and responses between Qwen web and the local daemon in semi-automatic mode, with manual relay as a first-class fallback. This phase is a go/no-go gate.

## Implementation Status (Automated)
- [x] Browser extension scaffold (WXT, Manifest V3, minimal permissions, no eval, no external CDN)
- [x] Background service worker (reconnect with exponential backoff, heartbeat alarm)
- [x] Content script (only on https://chat.qwen.ai/*)
- [x] Sidebar inside Shadow DOM
- [x] Sidebar elements present (daemon status, Qwen health, Start Run, prompt preview, approve/reject, manual relay, pause/cancel)
- [x] Interceptor DISARMED by default
- [x] MutationObserver not started until Start Run clicked
- [x] DOM adapter interface implemented (selector abstraction: data-attribute, aria-label, placeholder, role, visible-text, dom-heuristic)
- [x] DOM adapter concrete class (QwenDomAdapter)
- [x] DOM contract abstracted; no brittle hardcoded selectors without fallback
- [x] Multiple selector strategies implemented
- [x] DOM contract test exists (tests/mock-qwen/index.html simulates elements)
- [x] Completion detection signals (stop button absence, mutation debounce, text stability, copy/regenerate visibility, sanity check)
- [x] RESPONSE_UNCERTAIN state reachable
- [x] User override button (Mark complete / Submit Response) present
- [x] React-safe textarea injection (native value setter, input/change events, verification)
- [x] Auto-send disabled by default (manual confirmation required)
- [x] Single active tab binding implemented (chrome.storage.local tracking of boundTabId)
- [x] Second tab claim rejection logic (popup/sidebar check against stored runId)
- [x] Tab heartbeat mechanism (chrome.alarms + WebSocket heartbeat message)
- [x] Heartbeat loss rules implemented correctly in daemon (RELAY_WAITING / NEEDS_HUMAN based on state)
- [x] Manual relay panel (copy prompt, attachment instructions implicit in copy, paste response box, submit button)
- [x] Manual relay normalization (strip HTML, normalize whitespace, preserve code blocks, preserve JSON/XML blocks)
- [x] Manual relay uses same parser path as automatic responses (ParserStrategies.parse called uniformly)
- [x] Daemon-side prompt builder skeleton (preamble with protocol_version, run_id, nonce, skill prompt, memory, tools)
- [x] Daemon-side nonce generation per run (generate_nonce)
- [x] Protocol version in preamble (PROTOCOL_VERSION = "1.7")
- [x] Parser strategies implemented: strict nonce-tagged JSON, fenced ```json, fenced ```qpp, JSON repair, schema validation, nonce validation
- [x] Unified validation strike counter (ValidationStrikeCounter)
- [x] First invalid turn sends reformat (record_invalid_turn returns True when strikes < max)
- [x] Second invalid turn moves to NEEDS_HUMAN (strikes >= max)
- [x] Session health detection (OK, needs_login, challenge_detected, rate_limited_suspected, DOM_broken)
- [x] Login-wall detection (findLoginWall adapter method + health mapping)
- [x] Challenge banner detection (findChallengeBanner adapter method + health mapping)
- [x] Suspected rate-limit detection (text analysis for rate limit keywords)
- [x] Mock Qwen page (tests/mock-qwen/index.html) with simulated textarea, send button, streaming, stop button, copy button, login wall, challenge banner
- [x] E2E test skeleton (tests/e2e/qwen-pp-e2e.spec.ts) covering interception, completion, manual relay, second tab rejection, heartbeat loss, invalid tool call flow, nonce mismatch

## Live Qwen Testing Status
- [BLOCKED] Live Qwen web testing requires a real account, live session, and automated Playwright execution against https://chat.qwen.ai/*.
- [BLOCKED] Playwright and dependencies not installed in this sandbox environment.
- [BLOCKED] No live Qwen account configured; no automated interaction performed.
- [MANUAL ONLY] Live checklist below must be executed by user manually.

## Go / No-Go Report Template

### Go Criteria
- [ ] All automated mock tests pass.
- [ ] Manual live checklist executed successfully (or explicitly blocked with reason).
- [ ] No account risk signals observed during live test.
- [ ] No infinite retry loops triggered.
- [ ] Stop on challenge/login wall/rate-limit suspicion works correctly.
- [ ] No secrets leaked in prompts or logs.
- [ ] Interceptor remains disarmed when not in active run.
- [ ] Manual relay produces the same daemon event stream as automatic DOM extraction.

### No-Go Criteria (any one blocks progression)
- [ ] Mock E2E tests fail.
- [ ] Live test shows prompt injection into non-target elements.
- [ ] Nonce validation fails incorrectly (false positive).
- [ ] Manual relay uses a different parser path from automatic extraction.
- [ ] Auto-send triggers without explicit user confirmation.
- [ ] Second tab binds to same run without rejection.
- [ ] Heartbeat loss does not transition to correct state.
- [ ] Secret redaction fails (secret appears in Qwen prompt or daemon log).
- [ ] Extension requests broad host permissions or uses eval.
- [ ] Interceptor runs before Start Run (violates DISARMED default).

### Phase 0.5 Status Recommendation
If any No-Go criteria are met: **BLOCKED**. Do not proceed to Phase 1 (full autonomy, sandbox supervision, full tool execution) until Phase 0.5 passes.

## Manual Live-Test Checklist (Blocked — Execute Manually)

Instructions: Perform these steps manually in a browser with the extension loaded in development mode and the daemon running (`python -m daemon.qpp_daemon.main --dev` or via `make dev`).

### Pre-Test Setup
- [ ] Load extension from `apps/extension` in Chrome/Edge developer mode.
- [ ] Start daemon: verify `doctor` reports OK (`python -m daemon.qpp_daemon.cli doctor`).
- [ ] Verify localhost binding (`netstat` or `ss` shows 127.0.0.1:* or expected port).
- [ ] Inspect `~/.qwen-pp/runtime/daemon.json` exists and has `token`, `port`, `pid`, `version`.
- [ ] Inspect storage directories (`~/.qwen-pp/db/`, `runs/`, `artifacts/`, `logs/`, `runtime/`) created with `0o700`.

### Login and Health
- [ ] Open https://chat.qwen.ai/ in a browser tab.
- [ ] Verify login state (logged in or not, as appropriate for testing).
- [ ] Verify sidebar appears (if injected) or popup shows status.
- [ ] Verify interceptor shows DISARMED before any Start Run.

### Basic Relay Loop (Semi-Automatic Mode)
- [ ] Click **Start Run** in sidebar or popup.
- [ ] Verify daemon creates a run (check SQLite `runs` table or event log).
- [ ] Verify session nonce is generated (check `daemon.json` or daemon log).
- [ ] Verify prompt preview appears in sidebar.
- [ ] Verify prompt contains protocol_version (`1.7`), run_id, nonce, and task.
- [ ] Click **Send** or manually inject prompt into Qwen textarea.
- [ ] Verify Qwen web responds.
- [ ] Verify extension detects response (completion detection signals: stop button absence, mutation debounce, text stability).
- [ ] Verify daemon parses response (check event_store table for PARSING / FINAL_ANSWER / TOOL_PROPOSED events).
- [ ] Verify nonce validated correctly.
- [ ] If response contains a tool call, verify policy check runs (approval requested if dangerous action).
- [ ] Click **Approve** or **Reject** in sidebar.
- [ ] Verify state transitions correctly (`POLICY_CHECK` → `AWAITING_APPROVAL` → `EXECUTING_TOOL` or `NEEDS_HUMAN`).
- [ ] Verify sandbox image builds (`make sandbox-image`).

### Survival Test (20+ Semi-Automatic Turns)
- [ ] Run at least 20 consecutive turns without manual restart.
- [ ] Verify no memory leaks or runaway retries.
- [ ] Verify heartbeat remains active (daemon log shows heartbeat events; no transition to `RELAY_WAITING` unless tab lost).
- [ ] Verify state machine stays in valid states; no unexpected `FAILED` or `CANCELED`.

### Manual Relay (First-Class Fallback)
- [ ] Click **Pause / Cancel** to stop automatic observation.
- [ ] Use **Manual Relay** panel: copy prompt from sidebar, paste into Qwen web manually, observe response.
- [ ] Paste response back into manual relay box and click **Submit Response**.
- [ ] Verify daemon event stream shows the same `RESPONSE_COMPLETE` or `PARSE` events as automatic mode.
- [ ] Verify parser uses the same `ParserStrategies.parse()` path (check daemon code; no separate manual parser branch).

### Manual Relay with DOM Adapter Disabled
- [ ] Temporarily disable adapter (simulate broken DOM contract: rename selectors, break textarea visibility).
- [ ] Verify extension does not crash or produce unsafe behavior.
- [ ] Use manual relay to complete a turn.
- [ ] Verify no arbitrary code execution or unsafe tool calls triggered by broken adapter.

### Second Tab Rejection
- [ ] Open a second browser tab to https://chat.qwen.ai/.
- [ ] Click **Start Run** in second tab.
- [ ] Verify second tab is rejected or does not bind to the existing `run_id` (check sidebar or daemon event log for `SessionError` or `TabLost`).

### Heartbeat Loss Rules
- [ ] During `AWAITING_USER_SEND` / `AWAITING_BRAIN` / `STREAMING` / `RESPONSE_UNCERTAIN` / `OUTBOUND_FIREWALL` / `COMPACTING`: close the bound tab or disconnect network.
- [ ] Verify daemon transitions to `RELAY_WAITING` (check event log or dashboard).
- [ ] During `EXECUTING_TOOL` or `AWAITING_APPROVAL`: disconnect.
- [ ] Verify daemon transitions to `NEEDS_HUMAN` (not `RELAY_WAITING`).

### Invalid Tool Call Flow
- [ ] Manually inject a response containing a malformed tool call (missing nonce, invalid JSON, wrong schema).
- [ ] Verify first failure triggers a reformat request (`reformat` event or prompt change).
- [ ] Verify second failure moves to `NEEDS_HUMAN` (check event log for `NEEDS_HUMAN` entry).

### Nonce Mismatch Rejection
- [ ] Modify pasted response nonce or inject a response from a previous turn.
- [ ] Verify daemon rejects with `NonceError` and does not execute the tool call.

### Session Health Detection
- [ ] Trigger login wall (log out or navigate to login page in tab).
- [ ] Verify session health shows `needs_login`.
- [ ] Trigger challenge banner (simulate or observe if Qwen shows one).
- [ ] Verify session health shows `challenge_detected`.
- [ ] Trigger suspected rate limit (rapid repeated requests).
- [ ] Verify session health shows `rate_limited_suspected`.
- [ ] Break DOM adapter (hide textarea, remove selectors).
- [ ] Verify session health shows `DOM_broken`.

### Safety Checks (Critical — Do Not Skip)
- [ ] Verify no secrets appear in prompts (test with a dummy `AWS_SECRET_ACCESS_KEY=test123`; check prompt in sidebar preview and daemon log for `[REDACTED:secret]`).
- [ ] Verify outbound firewall works (check `daemon/qpp_daemon/firewall/` logic or event log for redacted output).
- [ ] Verify no telemetry sent (check network tab for unexpected outbound connections besides localhost and chat.qwen.ai).
- [ ] Verify auto-send does not trigger automatically (manually verify no prompt is sent without user action or confirmation).
- [ ] Verify extension does not observe or parse normal Qwen conversations before Start Run (no MutationObserver events before `armed` state; check console or event log).
- [ ] Verify extension does not store secrets (inspect `chrome.storage.local` for secret content; verify only `runId`, `armed`, `token` references stored).
- [ ] Verify no arbitrary shell execution allowed by default (local fallback disabled; check config `local_fallback.enabled` = false).
- [ ] Verify approval required for dangerous actions (`repo.apply_patch`, `shell.run`, `git.commit`, etc.).

### Stop Conditions (If Observed, Stop Immediately)
- [ ] Any account suspension, ban, or warning from Qwen web.
- [ ] Any unexpected outbound network call from extension or daemon (other than localhost and chat.qwen.ai).
- [ ] Any crash of browser, daemon, or operating system.
- [ ] Any prompt leak of real secrets (passwords, API keys, tokens) to Qwen web.
- [ ] Any unauthorized git push or destructive file operation without explicit approval.
- [ ] Any infinite loop or runaway retry that consumes excessive resources.
- [ ] Any failure of nonce validation that allows replay of old responses.

### Post-Test Verification
- [ ] Export debug bundle (if implemented) and verify secret redaction.
- [ ] Check daemon event log (`~/.qwen-pp/db/`) for recoverability (restart daemon; verify last run state restored).
- [ ] Verify no critical TODO remains in `daemon/` or `apps/extension/src/`.

## Blocked Manual Checklist (From Automated Testing)
The following items could not be performed automatically in this sandbox and are marked BLOCKED. They must be executed manually before Phase 0.5 can be declared complete.

- [BLOCKED] Open Qwen web manually and observe sidebar injection.
- [BLOCKED] Click Start Run and observe daemon event creation.
- [BLOCKED] Send one simple prompt and observe response parsing.
- [BLOCKED] Inject one tool result and observe approval flow.
- [BLOCKED] Survive 20+ semi-automatic turns without manual restart.
- [BLOCKED] Test manual relay with DOM adapter temporarily disabled.
- [BLOCKED] Verify no account risk signals (suspension, challenge blocks, rate limits triggered incorrectly).
- [BLOCKED] Verify no infinite retry loops.
- [BLOCKED] Confirm stop on challenge/login wall/rate-limit suspicion works correctly.

## Known Limitations at Phase 0.5
- Playwright and browser automation dependencies not installed; E2E tests written but not executed automatically.
- Live Qwen account interaction requires manual user execution.
- Sandbox supervision (Docker sandbox execution) implemented in config but not fully integrated with tool execution path (awaiting Phase 1+).
- Memory retrieval mechanism (FTS5) configured in database but retrieval logic minimal.
- Skill selection mechanism present in config (`skills/builtin/`) but selection logic basic.
- Prompt preview shows skeleton content; full dynamic prompt assembly requires Phase 1.
- Dashboard served by daemon is minimal HTML; full React dashboard bundle awaits Phase 4.
- Extension sidebar uses inline HTML for this spike; full React Shadow DOM mount awaits final build optimization.
- WebSocket reconnection uses basic exponential backoff (5s interval); more sophisticated jitter/backoff can be added.
- Manual relay panel does not include attachment upload mechanism (attachment instructions implicit in manual process; file upload mechanism not implemented in v1).

## Follow-Ups Before Phase 1
- Execute manual checklist above.
- Resolve any BLOCKED items.
- Confirm mock E2E tests pass (run `npm test` in `apps/extension/` after installing dependencies).
- Confirm Playwright E2E passes (`npx playwright test` in `tests/e2e/` after installing Playwright and browser binaries).
- If any No-Go criteria are met, fix before proceeding.
