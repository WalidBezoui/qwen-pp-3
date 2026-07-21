# Brain Providers — QPP v1.8 Multi-Brain

## Overview
QPP v1.8 supports multiple web brains via a provider registry. Default remains **qwen** for backward compat. Supported: `qwen` (chat.qwen.ai) and `deepseek` (chat.deepseek.com).

Adding a third brain touches ≤3 files per side (daemon provider + extension provider + adapter).

## Provider Registry

### Daemon Side `daemon/qpp_daemon/web_brain/providers/`
- `base.py` — `BrainProvider` dataclass (id, origins, match_patterns, selectors metadata, prompt_quirks, health_phrases, auto_send_defaults, tos_url)
- `qwen.py` — QwenProvider, `deepseek.py` — DeepSeekProvider
- `registry.py` — `get_provider(id)`, `detect_from_origin(url)`, `list_providers()`, `is_supported()`

### Extension Side `apps/extension/lib/providers/`
- `types.ts` — `ProviderId`, `SelectorConfigSet`, `BrainProviderDefinition`
- `qwen.ts`, `deepseek.ts` — provider definitions (selectors, health phrases, auto-send defaults)
- `detector.ts` — `detectProviderFromUrl(url)` => qwen|deepseek
- `registry.ts` — `getProvider(id)`, `getProviderByOrigin(url)`, `getAllMatchPatterns()`

### DOM Adapter `apps/extension/lib/dom-adapter/`
- `base.ts` — `BaseDomAdapter` implements generic scanning, visibility, injection, observer, `stripProviderWrapper` (<think> stripping)
- `qwen.ts` — `QwenDomAdapter extends Base`
- `deepseek.ts` — `DeepSeekDomAdapter extends Base` with DeepThink toggle avoidance, streaming heuristic, extra stripping
- `index.ts` — `adapterFactory(id)`, `detectAdapterFromUrl(url)`

## Selectors — Resilient Heuristics (Not Hashed Classnames)

**Anti-pattern:** Anchoring to build-hash classes like `.f9bf7997` — these rotate on every deploy → maintenance trap. Use semantic / attribute / placeholder / role / positional heuristics.

### Qwen (stable)
- textarea: `[data-testid='chat-input']`, `[aria-label='Type a message']`, `textarea[placeholder*='message']`, `[role='textbox']`
- send: `[aria-label*='Send' i]`, `[data-testid*='send' i]`, `button[type='submit']`
- response: `[data-message-author-role='assistant']`, `.markdown-body`, `.prose`
- login: `.login-wall`, `[data-testid='login-wall']`
- rate-limit banner: `.ant-message-error`, `[data-testid='toast-error']`

### DeepSeek (candidate, not confirmed-by-live-DOM — treat as guesses)
- textarea: `textarea[placeholder*='Message DeepSeek' i]`, `textarea#chat-input`, `[contenteditable='true'][role='textbox']`
- send: `button[aria-label*='Send' i]`, `[data-testid='send-button']`, plus generic `button:has(svg)` near textarea
- response: `[data-role='assistant']`, `.ds-message--assistant`, `[class*='markdown']`, positional `.message-list > *:last-child`
- login: `.login-modal`, `[data-testid='login-modal']`, `[role='dialog']` with visible overlay + "Log in" text heuristic
- rate-limit: `.ds-toast-error`, `.ant-message-error`, plus phrases "server busy", "high traffic", "busy now"
- DeepThink toggle: button text `DeepThink` — must be excluded from send button search

**Design consequence:** Because selectors are guesses until live verification, adapter must fail closed to `NEEDS_HUMAN` + manual relay, and `doctor` command validates selectors.

## Prompt Quirks

### Qwen
- No special thinking handling, but may emit thinking tags in some modes.
- JSON instruction: one JSON object alone.

### DeepSeek
- **R1 DeepThink mode** emits `<think>...</think>` before final answer. Parser strips these tags before JSON extraction (daemon side `clean_thinking_tags`, extension side `stripProviderWrapper`).
- Instruction: reasoning inside `<think>`, final JSON AFTER closing tag.
- Multi-part ACK must be exactly `ACK PART x/y`.
- Rate-limit copy: "Server busy", "High traffic", "Busy now", "Try again later" — added to health detection.

## Protocol v1.8 Changes

Preamble now includes Provider field (additive, optional, defaults to qwen):

```
[QPP Protocol v1.8]
Run ID: ...
Nonce: ...
Provider: deepseek
Task: ...
---
[Provider Note] ...
```

Parser pipeline: `clean_unicode_whitespace → strip_ab_comparison → clean_thinking_tags → clean_line_numbers → extract_balanced_json_objects → {strict, fenced, repair}`.

WS messages carry `provider` field:

```json
{"type":"create_run","provider":"deepseek","origin":"https://chat.deepseek.com"}
{"type":"run_created","run_id":"...","nonce":"...","provider":"deepseek"}
{"type":"inject_prompt","run_id":"...","provider":"deepseek","prompt":"..."}
{"type":"response_observed","text":"...","provider":"deepseek"}
```

Old packets without provider → default qwen.

## Provider Mismatch Guard

Invariant: one active run / one bound tab extended to include provider.

- `background.ts` stores `boundProvider` alongside `boundTabId`/`runId`.
- Daemon in-memory `bound_runs` dict tracks provider per run_id, plus DB columns `provider` and `bound_provider`.
- If second tab from different provider tries to claim same run_id, daemon rejects with `provider_mismatch` message, surfaced in sidebar/overlay, requires explicit user rebind (`type: rebind_run, consent:true`).
- DB migration `b2c3d4e5f6a7_add_provider_v18.py` adds columns.

## Auto-Send Per-Provider

- Config `brain.default` = "qwen", `supported` = ["qwen","deepseek"], `auto_detect` = true.
- Auto-send disabled by default, explicit opt-in required **per provider**: `QPP_AUTO_SEND_CONFIRMED_QWEN=true` or `QPP_AUTO_SEND_CONFIRMED_DEEPSEEK=true` or global `QPP_AUTO_SEND_CONFIRMED=true`.
- Warning message per-provider includes ToS URL.
- DeepSeek gets wider delay: min 8s max 90s (daemon) / 5s-12s (extension) pending live observation.

## ToS Verification Warning

- Qwen: https://chat.qwen.ai/tos
- DeepSeek: https://www.deepseek.com/terms
- Both require user verification that using QPP relay complies with current ToS. Extension shows provider badge and ToS link? (future).

## Doctor / Health Checks

- `qppd doctor` (cli.py) now checks:
  - provider registry (count, origins, tos)
  - DB provider column existence
  - Parser think-tag stripping
  - Prompt builder provider-aware
- Extension: `window.qppDoctor()` in console returns selector health per provider (textarea, send, response, login, rate-limit, streaming, recommendation).
- Mock fixtures: `apps/extension/tests/mock-deepseek.html` (and existing mock-qwen) for unit testing without live account.

## Testing

- `daemon/tests/test_providers.py` — registry, origin detection, supported ids.
- `daemon/tests/test_parser_deepseek.py` — think-tag stripping, mixed reasoning+JSON, pure final-answer with tags, final answer cleaning.
- `daemon/tests/test_prompt_builder_provider.py` — provider field present, quirks present.
- `apps/extension/tests/mock-deepseek.html` — manual/Playwright: inject/read/observe/health.

## Adding a New Provider (Example: Claude)

1. Daemon: create `providers/claude.py` subclassing BrainProvider, add to `registry.py`.
2. Extension: create `lib/providers/claude.ts` definition, `lib/dom-adapter/claude.ts` adapter, register in `providers/registry.ts` and `dom-adapter/index.ts`.
3. Manifest: add `https://claude.ai/*` to `wxt.config.ts` host_permissions.
4. No core loop changes — registry picks it up.
5. Add mock HTML fixture + e2e test.
6. Bump supported list in config.

## Open Items

- Live DOM verification for DeepSeek selectors — must be done with real account before enabling auto-send in prod.
- DeepSeek model choice (V3 vs R1) — currently manual toggle; future detect toggle state and include in prompt context.
- Skill templates per-provider variants — currently single template with `{provider}` variable safe.
- Dashboard: show provider column in runs list (done), filter by provider (future).
