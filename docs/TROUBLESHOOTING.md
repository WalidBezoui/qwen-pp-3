# Troubleshooting v1.8 Multi-Brain

## Common Issues
- **Run stuck in AWAITING_BRAIN**: check heartbeat; tab may have lost; try manual relay. Check provider badge matches open tab.
- **Nonce mismatch**: response from wrong turn or replay; check run_id and session_nonce. Provider field does not affect nonce.
- **Policy denied**: tool requires approval by default; approve in dashboard or sidebar.
- **Sandbox error**: Docker image not built or network disabled; verify sandbox-image target.
- **Secret redacted in log**: expected behavior; audit log confirms redaction without storing secret.
- **Heartbeat loss**: transition depends on current state; EXECUTING_TOOL or AWAITING_APPROVAL -> NEEDS_HUMAN; others -> RELAY_WAITING. Includes provider in log.
- **Provider mismatch**: Run bound to Qwen but opened DeepSeek tab (or vice versa). Error PROVIDER_MISMATCH surfaces in sidebar/overlay. Options: rebind with explicit consent (button), start new run on desired provider, close mismatched tab.
- **DOM broken / selector failure**: Site may have updated DOM (hashed classnames rotating). Run `window.qppDoctor()` in console (exposed by extension) to get selector health report. Also `qppd doctor` CLI checks provider registry and parser think-tag stripping. Fallback to manual relay (same parser path).
- **DeepSeek Server busy / High traffic**: DeepSeek free tier often shows "Server busy, please try again later" or "High traffic". Detected as rate-limit, auto-send pauses and manual relay enabled. Wider auto-send jitter (8-90s daemon, 5-12s extension) reduces risk but manual mode recommended.
- **DeepSeek <think> tags break JSON**: Parser now strips <think>...</think> iteratively handling nested. If still fails, manual relay with cleaned text works. Ensure final JSON is after closing </think>.
- **Auto-send not working for DeepSeek**: Requires per-provider opt-in: `QPP_AUTO_SEND_CONFIRMED_DEEPSEEK=true` or global `QPP_AUTO_SEND_CONFIRMED=true`. Check env and settings. Manual mode remains default.
- **Extension not injecting on DeepSeek**: Manifest now includes `chat.deepseek.com` and `www.chat.deepseek.com`. Reload extension after update, ensure host_permissions granted, check `chrome://extensions` errors.

## Recovery Hints
- Use `make doctor` or `qppd doctor` to check daemon health, auth, migrations, provider registry, parser think-tag stripping, prompt builder provider-aware, DB provider column.
- In browser console, run `window.qppDoctor()` and `window.qppDetectProvider()` to check selector health for current provider.
- Check SQLite event table for state history (`daemon/migrations`) — runs table now has provider and bound_provider columns.
- Export debug bundle (redacted) includes provider field.
- Verify Qwen ToS https://chat.qwen.ai/tos and DeepSeek ToS https://www.deepseek.com/terms manually per provider used.
- Test fixtures: `apps/extension/tests/mock-deepseek.html` for DeepSeek selector tests, `apps/extension/tests/mock-qwen.html` for Qwen.
- Logs: `~/.qwen-pp/logs/ws_traffic.log` now includes provider in entries.

